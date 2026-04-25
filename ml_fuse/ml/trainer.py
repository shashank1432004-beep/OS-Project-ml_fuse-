import time
import logging
import threading
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

from ml.predictor import UsagePredictor
from ml.anomaly import AnomalyDetector


class BackgroundTrainer:
    def __init__(self,
                 predictor: UsagePredictor,
                 anomaly_detector: AnomalyDetector,
                 db_path: Optional[Path] = None,
                 interval: int = 60):

        self.predictor = predictor
        self.anomaly_detector = anomaly_detector
        self.db_path = db_path or Path("data/ml_fuse.db")
        self.interval = interval

        self.running = False
        self.thread: Optional[threading.Thread] = None

    # ── Public API ─────────────────────────────

    def start(self):
        self.running = True
        self.thread = threading.Thread(
            target=self._loop,
            daemon=True
        )
        self.thread.start()

        log.info("[Trainer] Started")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()

        log.info("[Trainer] Stopped")

    # ── Training Loop ─────────────────────────

    def _loop(self):
        while self.running:
            try:
                self._train_once()
            except Exception as e:
                log.error(f"[Trainer] Error: {e}")

            time.sleep(self.interval)

    def _train_once(self):
        events = self._fetch_events()

        if len(events) < 20:
            log.info("[Trainer] Not enough data")
            return

        log.info(f"[Trainer] Training on {len(events)} events")

        p_metrics = self.predictor.train(events)
        a_metrics = self.anomaly_detector.train(events)

        log.info(f"[Trainer] Predictor: {p_metrics}")
        log.info(f"[Trainer] Anomaly: {a_metrics}")

    # ── Fetch Events (FIXED) ─────────────────────────

    def _fetch_events(self):
        try:
            from core.db import get_connection

            with get_connection(self.db_path) as conn:
                rows = conn.execute("""
                    SELECT timestamp, path, operation, size
                    FROM access_events
                """).fetchall()

            events = []
            for r in rows:
                events.append({
                    "timestamp": float(r[0]),
                    "path": str(r[1]),
                    "operation": str(r[2]),
                    "size": int(r[3])
                })

            return events

        except Exception as e:
            log.error(f"[Trainer] DB error: {e}")
            return []