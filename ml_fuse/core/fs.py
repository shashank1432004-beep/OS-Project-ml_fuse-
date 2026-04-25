import os
import time
import logging
from pathlib import Path

from core.db import init_db
from core.logger import init_logger

log = logging.getLogger(__name__)


class VirtualFS:
    def __init__(self, backing_dir):
        self.backing = str(Path(backing_dir).resolve())
        Path(self.backing).mkdir(parents=True, exist_ok=True)

        init_db()
        self.logger = init_logger()

        self.smart_cache = None
        self.predictor = None
        self.anomaly_detector = None

        self._ops = {"read": 0, "write": 0}

        # cooldown for anomaly spam
        self._cooldown = {}

    def _full(self, path):
        return os.path.join(self.backing, path)

    def _log(self, path, op, size=0):
        if self.logger:
            self.logger.log(path, op, size, 0)
        self._ops[op] += 1

    # ✅ FIXED READ
    def read(self, path):
        full = self._full(path)

        # cache
        if self.smart_cache:
            cached = self.smart_cache.get(path)
            if cached is not None:
                self._ops["read"] += 1
                return cached

        if not os.path.exists(full):
            return b""

        with open(full, "rb") as f:
            data = f.read()

        if self.smart_cache:
            self.smart_cache.put(path, data)

        # anomaly (with cooldown)
        if self.anomaly_detector:
            try:
                now = time.time()
                last = self._cooldown.get(path, 0)

                if now - last > 5:
                    events = [{
                        "timestamp": now,
                        "path": path,
                        "operation": "read",
                        "size": len(data)
                    }]

                    score, is_anomaly = self.anomaly_detector.score(path, events)

                    if is_anomaly:
                        log.warning(f"⚠️ ANOMALY DETECTED on {path}: score={score:.2f}")
                        self._cooldown[path] = now
            except:
                pass

        self._log(path, "read", len(data))
        return data

    # ✅ FIXED WRITE (THIS WAS MISSING / BROKEN)
    def write(self, path, data):
        full = self._full(path)

        os.makedirs(os.path.dirname(full), exist_ok=True)

        with open(full, "wb") as f:
            f.write(data)

        if self.smart_cache:
            self.smart_cache.invalidate(path)

        self._log(path, "write", len(data))

    # ✅ FIXED NAME (matches main.py)
    def get_stats(self):
        return {"op_counts": self._ops}

    def shutdown(self):
        if self.logger:
            self.logger.stop()


# factory
def create_fs(backing_dir):
    return VirtualFS(backing_dir)