import time
import threading

class CacheEntry:
    def __init__(self, path, data, size, score=0.5):
        self.path = path
        self.data = data
        self.size = size
        self.last_hit = time.time()
        self.hits = 0
        self.score = score   # ML score

    def touch(self):
        self.last_hit = time.time()
        self.hits += 1

    def eviction_score(self):
        age = time.time() - self.last_hit

        recency = 1 / (1 + age)
        frequency = min(1, self.hits / 10)
        ml_score = self.score

        # 🔥 FINAL FORMULA (IMPORTANT)
        return 0.3 * recency + 0.2 * frequency + 0.5 * ml_score


class SmartCache:
    def __init__(self, max_size_mb=128, predictor=None):
        self.max_size = max_size_mb * 1024 * 1024
        self.predictor = predictor

        self.cache = {}
        self.current_size = 0
        self.lock = threading.RLock()

        self.hits = 0
        self.misses = 0
        self.evictions = 0

        # 🔥 store history for ML
        self.access_history = {}

    # ── GET ─────────────────────────────

    def get(self, path):
        with self.lock:
            entry = self.cache.get(path)

            if entry is None:
                self.misses += 1
                return None

            entry.touch()
            self.hits += 1

            self._record_access(path)

            return entry.data

    # ── PUT ─────────────────────────────

    def put(self, path, data):
        size = len(data)

        if size > self.max_size:
            return False

        with self.lock:
            if path in self.cache:
                self._remove(path)

            while self.current_size + size > self.max_size:
                self._evict()

            # 🔥 ML SCORE
            score = self._predict_score(path)

            entry = CacheEntry(path, data, size, score)

            self.cache[path] = entry
            self.current_size += size

            self._record_access(path)

        return True
    def invalidate(self, path):
        with self.lock:
            if path in self.cache:
                self._remove(path)


    # ── ML INTEGRATION ───────────────────

    def _predict_score(self, path):
        if not self.predictor:
            return 0.5

        events = self.access_history.get(path, [])

        try:
            return self.predictor.predict(path, events)
        except:
            return 0.5

    def _record_access(self, path):
        now = time.time()

        if path not in self.access_history:
            self.access_history[path] = []

        self.access_history[path].append({
            "timestamp": now,
            "path": path,
            "operation": "read",
            "size": 0
        })

        # keep last 50 events
        if len(self.access_history[path]) > 50:
            self.access_history[path] = self.access_history[path][-50:]

    # ── EVICTION ─────────────────────────

    def _remove(self, path):
        entry = self.cache.pop(path)
        self.current_size -= entry.size

    def _evict(self):
        if not self.cache:
            return

        victim = min(
            self.cache.values(),
            key=lambda e: e.eviction_score()
        )

        self._remove(victim.path)
        self.evictions += 1

    # ── STATS ───────────────────────────

    def stats(self):
        total = self.hits + self.misses
        hit_rate = self.hits / total if total else 0

        return {
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(hit_rate, 3),
            "evictions": self.evictions,
            "size_mb": round(self.current_size / (1024 * 1024), 2),
        }