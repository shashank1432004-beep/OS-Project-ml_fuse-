from flask import Flask, jsonify
from flask_cors import CORS
from core.fs import create_fs
from cache.smart_cache import SmartCache
from ml.predictor import UsagePredictor
from ml.anomaly import AnomalyDetector
from ml.trainer import BackgroundTrainer
import threading

app = Flask(__name__)
CORS(app, origins=["http://localhost:1420", "tauri://localhost"])

# Initialize system
fs = create_fs("storage")

predictor = UsagePredictor()
anomaly = AnomalyDetector()
cache = SmartCache(predictor=predictor)

fs.smart_cache = cache
fs.predictor = predictor
fs.anomaly_detector = anomaly

trainer = BackgroundTrainer(predictor, anomaly, interval=30)
trainer.start()

# Run simulation
from scripts.simulate import simulate
threading.Thread(target=simulate, args=(fs, 2000), daemon=True).start()

@app.route("/")
def index():
    return "ML-Fuse API is running. Access metrics at <a href='/metrics'>/metrics</a>"

@app.route("/metrics")
def metrics():
    stats = fs.get_stats()["op_counts"]
    cache_stats = fs.smart_cache.stats()
    return jsonify({
        "read": stats["read"],
        "write": stats["write"],
        "hit_rate": cache_stats["hit_rate"],
        "hits": cache_stats["hits"],
        "misses": cache_stats["misses"]
    })

if __name__ == "__main__":
    # Using 0.0.0.0 ensures it is accessible on all local network interfaces
    app.run(host="0.0.0.0", port=5000, debug=False)
