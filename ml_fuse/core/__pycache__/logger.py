import queue
import threading
import time
from typing import Optional, List

from core.db import log_event


class AccessEvent:
    def __init__(self, path, operation, size=0, duration_ms=0):
        self.timestamp = time.time()
        self.path = path
        self.operation = operation
        self.size = size
        self.duration_ms = duration_ms


class AccessLogger:
    def __init__(self, batch_size=50, flush_interval=2.0):
        self.batch_size = batch_size
        self.flush_interval = flush_interval

        self.queue = queue.Queue(maxsize=10000)
        self.running = False
        self.thread: Optional[threading.Thread] = None

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()

    def log(self, path, operation, size=0, duration_ms=0):
        try:
            event = AccessEvent(path, operation, size, duration_ms)
            self.queue.put_nowait(event)
        except queue.Full:
            pass  # drop if queue full

    def _worker(self):
        while self.running:
            batch: List[AccessEvent] = []

            start = time.time()
            while (time.time() - start < self.flush_interval
                   and len(batch) < self.batch_size):

                try:
                    event = self.queue.get(timeout=0.1)
                    batch.append(event)
                except queue.Empty:
                    continue

            if batch:
                self._flush(batch)

    def _flush(self, batch: List[AccessEvent]):
        for e in batch:
            log_event(
                e.path,
                e.operation,
                e.size,
                e.duration_ms
            )


# ── Global Logger ─────────────────────────────

_logger: Optional[AccessLogger] = None


def init_logger() -> AccessLogger:
    global _logger
    _logger = AccessLogger()
    _logger.start()
    return _logger


def get_logger() -> AccessLogger:
    return _logger