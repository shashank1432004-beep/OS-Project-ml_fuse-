import time
import logging
import threading
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Tuple

log = logging.getLogger(__name__)

# Try importing sklearn
try:
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    import joblib
    SKLEARN_OK = True
except ImportError:
    SKLEARN_OK = False
    log.warning("sklearn not available, using heuristic anomaly detection")

from ml.features import build_features_for_file


class AnomalyDetector:
    THRESHOLD = -0.5

    def __init__(self,
                 model_dir: Optional[Path] = None,
                 contamination: float = 0.05):

        self.model_dir = model_dir or Path("data/models")
        self.model_path = self.model_dir / "anomaly.joblib"

        self.contamination = contamination

        self._model = None
        self._scaler = None
        self._trained = False
        self._lock = threading.Lock()

        self._cooldowns: Dict[str, float] = {}
        self._cooldown_secs = 300

    # ── Training ─────────────────────────────

    def train(self, all_events: List[Dict]) -> Dict:
        if not SKLEARN_OK:
            return {}

        import pandas as pd

        df = pd.DataFrame(all_events)

        if df.empty:
            return {"error": "no_data"}

        X_list = []

        for path in df["path"].unique():
            events = df[df["path"] == path].to_dict("records")
            feat = build_features_for_file(path, events)

            if feat is not None:
                X_list.append(feat)

        if len(X_list) < 10:
            return {"error": "not_enough_data"}

        X = np.vstack(X_list)

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        model = IsolationForest(
            contamination=self.contamination,
            random_state=42
        )

        model.fit(X_scaled)

        with self._lock:
            self._model = model
            self._scaler = scaler
            self._trained = True

        self._save()

        return {
            "trained_files": len(X_list)
        }

    # ── Detection ───────────────────────────

    def score(self, path: str, events: List[Dict]) -> Tuple[float, bool]:
        feat = build_features_for_file(path, events)

        if feat is None:
            return 0.0, False

        with self._lock:
            if not self._trained or self._model is None:
                return self._heuristic(events)

            model = self._model
            scaler = self._scaler

        try:
            X = scaler.transform(feat.reshape(1, -1))
            score = model.score_samples(X)[0]

            return float(score), score < self.THRESHOLD

        except:
            return self._heuristic(events)

    # ── Heuristic fallback ───────────────────

    def _heuristic(self, events: List[Dict]) -> Tuple[float, bool]:
        if not events:
            return 0.0, False

        now = time.time()

        recent = [e for e in events if now - e["timestamp"] < 300]

        if len(recent) > 50:
            return -0.6, True

        if len(recent) > 20:
            return -0.2, True

        return 0.2, False

    # ── Persistence ─────────────────────────

    def _save(self):
        if not SKLEARN_OK:
            return

        self.model_dir.mkdir(parents=True, exist_ok=True)

        joblib.dump({
            "model": self._model,
            "scaler": self._scaler
        }, self.model_path)

    def load(self):
        if not SKLEARN_OK or not self.model_path.exists():
            return False

        data = joblib.load(self.model_path)

        with self._lock:
            self._model = data["model"]
            self._scaler = data["scaler"]
            self._trained = True

        return True

    @property
    def is_trained(self):
        return self._trained