import time
import logging
import threading

from core.fs import create_fs
from ml.predictor import UsagePredictor
from ml.anomaly import AnomalyDetector
from ml.trainer import BackgroundTrainer
from cache.smart_cache import SmartCache
from scripts.simulate import simulate   # ✅ added

logging.basicConfig(level=logging.INFO)


def main():
    print("🚀 Starting ML-Fuse System...")

    # ── Initialize FS ─────────────────────
    fs = create_fs("storage")

    # ── ML Components ─────────────────────
    predictor = UsagePredictor()
    anomaly = AnomalyDetector()

    # ── Cache ────────────────────────────
    cache = SmartCache(max_size_mb=128, predictor=predictor)

    # ── Connect Everything ───────────────
    fs.smart_cache = cache
    fs.predictor = predictor
    fs.anomaly_detector = anomaly

    # ── Background Trainer ───────────────
    trainer = BackgroundTrainer(
        predictor,
        anomaly,
        interval=30
    )
    trainer.start()

    # 🔥 START SIMULATION IN BACKGROUND (IMPORTANT FIX)
    threading.Thread(
        target=simulate,
        args=(fs, 1000),
        daemon=True
    ).start()

    print("✅ System running... (Ctrl+C to stop)\n")

    try:
        while True:
            time.sleep(5)

            stats = fs.get_stats()
            cache_stats = cache.stats()

            print("📊 FS Ops:", stats["op_counts"])
            print("⚡ Cache:", cache_stats)
            print("-" * 50)

    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")

        fs.shutdown()
        trainer.stop()

        print("✅ Clean exit")


if __name__ == "__main__":
    main()