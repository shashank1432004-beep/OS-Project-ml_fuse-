import time
import logging
import threading
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Tuple

log = logging.getLogger(__name__)

# Try importing sklearn
try:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score
    import joblib
    SKLEARN_OK = True
except ImportError:
    SKLEARN_OK = False
    log.warning("sklearn not available, using fallback heuristic")

from ml.features import build_features_for_file, build_dataset


class UsagePredictor:
    def __init__(self,
                 model_dir: Optional[Path] = None,
                 n_estimators: int = 50):

        self.model_dir = model_dir or Path("data/models")
        self.model_path = self.model_dir / "predictor.joblib"

        self.n_estimators = n_estimators

        self._model = None
        self._scaler = None
        self._trained = False
        self._lock = threading.Lock()

    # ── Training ─────────────────────────────

    def train(self, all_events: List[Dict]) -> Dict:
        if not SKLEARN_OK:
            return {}

        X, y, paths = build_dataset(all_events)

        if len(X) == 0:
            return {"error": "no_data"}

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        scaler = StandardScaler()
        X_train = scaler.fit_transform(X_train)
        X_test = scaler.transform(X_test)

        model = RandomForestClassifier(
            n_estimators=self.n_estimators,
            random_state=42
        )

        t0 = time.time()
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        acc = accuracy_score(y_test, y_pred)

        with self._lock:
            self._model = model
            self._scaler = scaler
            self._trained = True

        self._save()

        return {
            "accuracy": round(acc, 4),
            "samples": len(X),
            "train_time": round(time.time() - t0, 2)
        }

    # ── Prediction ───────────────────────────

    def predict(self, path: str, events: List[Dict]) -> float:
        feat = build_features_for_file(path, events)

        if feat is None:
            return 0.1

        with self._lock:
            if not self._trained or self._model is None:
                return self._heuristic(events)

            model = self._model
            scaler = self._scaler

        try:
            X = scaler.transform(feat.reshape(1, -1))
            prob = model.predict_proba(X)[0][1]
            return float(prob)
        except:
            return self._heuristic(events)

    def predict_batch(self,
                      file_events: Dict[str, List[Dict]]
                      ) -> Dict[str, float]:

        scores = {}

        for path, events in file_events.items():
            scores[path] = self.predict(path, events)

        return scores

    # ── Fallback Heuristic ───────────────────

    def _heuristic(self, events: List[Dict]) -> float:
        if not events:
            return 0.1

        now = time.time()
        timestamps = [e["timestamp"] for e in events]

        last = max(timestamps)
        recency = np.exp(-(now - last) / 3600)

        recent_count = sum(1 for t in timestamps if now - t < 3600)
        frequency = min(1.0, recent_count / 10)

        return 0.6 * recency + 0.4 * frequency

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