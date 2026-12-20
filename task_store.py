"""SQLite-backed task ledger for background chat jobs.

This records task lifecycle separately from chat message text. It improves status
consistency but does not provide a durable worker queue across process restarts.
"""
import os
import sqlite3
import threading
import time

from db import DB_PATH

_RECONCILE_LOCK = threading.Lock()
_RECONCILED_PATHS = set()


def _store_key(db_path=None):
    path = str(db_path or DB_PATH)
    return path if path == ":memory:" or path.startswith("file:") else os.path.realpath(path)


def _connect(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_task_store(db_path=None):
    conn = _connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS background_tasks (
                job_id INTEGER PRIMARY KEY,
                username TEXT NOT NULL,
                room_id INTEGER NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','running','success','failed')),
                progress INTEGER NOT NULL DEFAULT 0 CHECK(progress BETWEEN 0 AND 100),
                result TEXT NOT NULL DEFAULT '',
                error TEXT NOT NULL DEFAULT '',
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_background_tasks_owner_room "
            "ON background_tasks(username, room_id, job_id)"
        )
        conn.commit()
        key = _store_key(db_path)
        with _RECONCILE_LOCK:
            if key not in _RECONCILED_PATHS:
                conn.execute(
                    "UPDATE background_tasks SET status='failed', progress=100, "
                    "result='توقفت المهمة بسبب إعادة تشغيل العامل قبل اكتمالها.', "
                    "error='انقطع العامل أو أُعيد تشغيل الخدمة قبل اكتمال المهمة.' "
                    "WHERE status IN ('pending', 'running')"
                )
                conn.commit()
                _RECONCILED_PATHS.add(key)
    finally:
        conn.close()


def create_task(job_id, username, room_id, db_path=None):
    init_task_store(db_path)
    now = time.time()
    conn = _connect(db_path)
    try:
        conn.execute(
            "INSERT INTO background_tasks "
            "(job_id, username, room_id, status, progress, created_at, updated_at) "
            "VALUES (?, ?, ?, 'pending', 0, ?, ?)",
            (int(job_id), str(username), int(room_id), now, now),
        )
        conn.commit()
    finally:
        conn.close()


def update_task(job_id, status, progress=None, result=None, error=None, db_path=None):
    if status not in {"pending", "running", "success", "failed"}:
        raise ValueError("invalid task status")
    init_task_store(db_path)
    fields = ["status=?", "updated_at=?"]
    values = [status, time.time()]
    if progress is not None:
        fields.append("progress=?")
        values.append(max(0, min(100, int(progress))))
    if result is not None:
        fields.append("result=?")
        values.append(str(result))
    if error is not None:
        fields.append("error=?")
        values.append(str(error))
    values.append(int(job_id))
    conn = _connect(db_path)
    try:
        cur = conn.execute(
            "UPDATE background_tasks SET " + ", ".join(fields) + " WHERE job_id=?",
            values,
        )
        conn.commit()
        return cur.rowcount == 1
    finally:
        conn.close()


def get_task(job_id, username, room_id, db_path=None):
    init_task_store(db_path)
    conn = _connect(db_path)
    try:
        row = conn.execute(
            "SELECT job_id, username, room_id, status, progress, result, error, "
            "created_at, updated_at FROM background_tasks "
            "WHERE job_id=? AND username=? AND room_id=?",
            (int(job_id), str(username), int(room_id)),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()
