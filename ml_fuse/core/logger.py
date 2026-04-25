import logging
from pathlib import Path
from typing import Optional
from core.db import log_event, DB_PATH

log = logging.getLogger(__name__)

class AccessLogger:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DB_PATH

    def log(self, path: str, operation: str, size: int = 0, duration_ms: float = 0):
        try:
            log_event(path, operation, size, duration_ms, self.db_path)
        except Exception as e:
            log.error(f"Failed to log event: {e}")

    def stop(self):
        # Placeholder for any cleanup if needed
        pass

def init_logger(db_path: Optional[Path] = None) -> AccessLogger:
    return AccessLogger(db_path)
