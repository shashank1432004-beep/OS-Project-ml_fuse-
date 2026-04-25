import time
import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple

# Feature names (for reference/debugging)
FEATURE_NAMES = [
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "access_count_1h",
    "access_count_24h",
    "seconds_since_last_access",
    "read_ratio",
    "write_ratio",
    "avg_size",
    "path_length",
]


def extract_temporal_features(timestamp: float) -> Dict:
    dt = pd.to_datetime(timestamp, unit='s')

    return {
        "hour_of_day": dt.hour,
        "day_of_week": dt.dayofweek,
        "is_weekend": int(dt.dayofweek >= 5),
    }


def build_features_for_file(path: str,
                            events: List[Dict],
                            now: Optional[float] = None
                            ) -> Optional[np.ndarray]:

    if not events:
        return None

    now = now or time.time()
    df = pd.DataFrame(events)

    if df.empty:
        return None

    df["timestamp"] = df["timestamp"].astype(float)

    # Time windows
    t1h = now - 3600
    t24h = now - 86400

    access_1h = int((df["timestamp"] > t1h).sum())
    access_24h = int((df["timestamp"] > t24h).sum())

    last_ts = df["timestamp"].max()
    seconds_since_last = max(0, now - last_ts)

    # Operation ratios
    reads = (df["operation"] == "read").sum()
    writes = (df["operation"] == "write").sum()
    total = reads + writes

    read_ratio = reads / total if total else 0
    write_ratio = writes / total if total else 0

    # Size features
    avg_size = df["size"].mean() if "size" in df else 0

    # Path feature
    path_length = len(path)

    temporal = extract_temporal_features(last_ts)

    vector = [
        temporal["hour_of_day"],
        temporal["day_of_week"],
        temporal["is_weekend"],
        access_1h,
        access_24h,
        seconds_since_last,
        read_ratio,
        write_ratio,
        avg_size,
        path_length
    ]

    return np.array(vector, dtype=np.float32)


def build_dataset(all_events, now=None, label_window_secs=3600):
    import numpy as np
    import pandas as pd
    import time

    now = now or time.time()

    if not all_events:
        return np.array([]), np.array([]), []

    df = pd.DataFrame(all_events)

    if df.empty:
        return np.array([]), np.array([]), []

    df["timestamp"] = df["timestamp"].astype(float)

    X_list = []
    y_list = []
    path_list = []

    for path in df["path"].unique():
        events = df[df["path"] == path].to_dict("records")

        feat = build_features_for_file(path, events, now=now)
        if feat is None:
            continue

        # 🔥 FORCE LABEL (IMPORTANT FIX)
        # if accessed recently → label 1, else 0
        last_access = max(e["timestamp"] for e in events)

        if now - last_access < 300:
            label = 1
        else:
            label = 0

        X_list.append(feat)
        y_list.append(label)
        path_list.append(path)

    if not X_list:
        return np.array([]), np.array([]), []

    return np.vstack(X_list), np.array(y_list), path_list