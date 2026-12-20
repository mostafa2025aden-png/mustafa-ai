import sqlite3
import unittest
from unittest.mock import patch

from db import PersistentDB, _connect_db


class RecordingThread:
    calls = []

    def __init__(self, target, args=(), kwargs=None, daemon=None):
        self.target = target
        self.args = args
        self.kwargs = kwargs or {}
        self.daemon = daemon
        type(self).calls.append(self)

    def start(self):
        pass


class PersistentDBTests(unittest.TestCase):
    def setUp(self):
        RecordingThread.calls = []
        self.raw = sqlite3.connect(":memory:")
        self.raw.execute(
            "CREATE TABLE mems (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, fact TEXT)"
        )
        self.db = PersistentDB(self.raw)

    def tearDown(self):
        self.db.close()

    def test_execute_queues_memory_after_successful_insert(self):
        with patch("db.threading.Thread", RecordingThread):
            self.db.execute(
                "INSERT INTO mems(username, fact) VALUES(?, ?)",
                ("mustafa", "single fact"),
            )
            self.db.commit()

        self.assertEqual(len(RecordingThread.calls), 1)
        self.assertEqual(RecordingThread.calls[0].args, ("mustafa", "single fact"))

    def test_executemany_queues_each_insert(self):
        rows = [("mustafa", "first"), ("mustafa", "second")]
        with patch("db.threading.Thread", RecordingThread):
            self.db.executemany(
                "INSERT INTO mems(username, fact) VALUES(?, ?)", iter(rows)
            )
            self.db.commit()

        self.assertEqual(
            [thread.args for thread in RecordingThread.calls],
            rows,
        )

    def test_rollback_discards_pending_memory_sync(self):
        with patch("db.threading.Thread", RecordingThread):
            self.db.execute(
                "INSERT INTO mems(username, fact) VALUES(?, ?)",
                ("mustafa", "rolled back"),
            )
            self.db.rollback()
            self.db.commit()

        self.assertEqual(RecordingThread.calls, [])
        self.assertEqual(self.raw.execute("SELECT COUNT(*) FROM mems").fetchone()[0], 0)

    def test_connection_creates_missing_parent_directory(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "nested", "state.sqlite3")
            conn = _connect_db(path)
            try:
                self.assertTrue(os.path.isdir(os.path.dirname(path)))
                self.assertEqual(conn.execute("PRAGMA busy_timeout").fetchone()[0], 30000)
                self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
                conn.execute("CREATE TABLE probe (id INTEGER PRIMARY KEY)")
                conn.commit()
            finally:
                conn.close()

    def test_connection_supports_memory_database(self):
        conn = _connect_db(":memory:")
        try:
            self.assertEqual(conn.execute("PRAGMA busy_timeout").fetchone()[0], 30000)
            conn.execute("CREATE TABLE probe (id INTEGER PRIMARY KEY)")
        finally:
            conn.close()

    def test_failed_insert_is_not_queued(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.db.execute(
                "INSERT INTO missing_table(username, fact) VALUES(?, ?)",
                ("mustafa", "invalid"),
            )
        self.assertEqual(self.db._pending_mems, [])


if __name__ == "__main__":
    unittest.main()
