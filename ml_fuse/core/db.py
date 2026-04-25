import sqlite3
import time
from pathlib import Path
from contextlib import contextmanager
from typing import Optional, List, Dict

DB_PATH = Path("data/ml_fuse.db")


@contextmanager
def get_connection(db_path: Optional[Path] = None):
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row

    try:
        yield conn
        conn.commit()
    except:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None):
    with get_connection(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS access_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL,
                path TEXT,
                operation TEXT,
                size INTEGER,
                duration_ms REAL
            )
        """)


def log_event(path: str, operation: str, size: int = 0,
              duration_ms: float = 0,
              db_path: Optional[Path] = None):

    with get_connection(db_path) as conn:
        conn.execute("""
            INSERT INTO access_events
            (timestamp, path, operation, size, duration_ms)
            VALUES (?, ?, ?, ?, ?)
        """, (time.time(), path, operation, size, duration_ms))


def get_events(limit: int = 100,
               path: Optional[str] = None,
               db_path: Optional[Path] = None) -> List[Dict]:

    with get_connection(db_path) as conn:
        if path:
            rows = conn.execute("""
                SELECT * FROM access_events
                WHERE path = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (path, limit)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM access_events
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,)).fetchall()

    return [dict(r) for r in rows]