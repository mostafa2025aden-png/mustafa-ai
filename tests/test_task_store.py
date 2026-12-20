import os
import sqlite3
import tempfile
import unittest

from task_store import create_task, get_task, init_task_store, update_task, _RECONCILED_PATHS, _store_key


class BackgroundTaskLedgerTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)

    def tearDown(self):
        if os.path.exists(self.path):
            os.unlink(self.path)

    def test_task_lifecycle_is_persisted(self):
        create_task(17, "owner", 3, self.path)
        pending = get_task(17, "owner", 3, self.path)
        self.assertEqual(pending["status"], "pending")
        self.assertEqual(pending["progress"], 0)

        self.assertTrue(update_task(17, "running", progress=35, db_path=self.path))
        self.assertTrue(update_task(17, "success", progress=100, result="finished", db_path=self.path))
        result = get_task(17, "owner", 3, self.path)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["progress"], 100)
        self.assertEqual(result["result"], "finished")

    def test_task_is_scoped_to_owner_and_room(self):
        create_task(18, "owner", 3, self.path)
        self.assertIsNone(get_task(18, "other", 3, self.path))
        self.assertIsNone(get_task(18, "owner", 4, self.path))

    def test_failure_state_keeps_error(self):
        create_task(19, "owner", 3, self.path)
        update_task(19, "failed", progress=100, error="provider failed", result="failed", db_path=self.path)
        result = get_task(19, "owner", 3, self.path)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error"], "provider failed")


    def test_interrupted_tasks_are_marked_failed_on_store_reinitialization(self):
        init_task_store(self.path)
        conn = sqlite3.connect(self.path)
        try:
            now = 100.0
            conn.executemany(
                "INSERT INTO background_tasks "
                "(job_id, username, room_id, status, progress, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (31, "owner", 3, "pending", 0, now, now),
                    (32, "owner", 3, "running", 40, now, now),
                    (33, "owner", 3, "success", 100, now, now),
                ],
            )
            conn.commit()
        finally:
            conn.close()

        # Simulate a fresh worker process that has not reconciled this database yet.
        _RECONCILED_PATHS.discard(_store_key(self.path))
        init_task_store(self.path)

        pending = get_task(31, "owner", 3, self.path)
        running = get_task(32, "owner", 3, self.path)
        completed = get_task(33, "owner", 3, self.path)
        self.assertEqual(pending["status"], "failed")
        self.assertEqual(running["status"], "failed")
        self.assertIn("إعادة تشغيل", pending["result"])
        self.assertEqual(completed["status"], "success")

    def test_invalid_status_is_rejected(self):
        create_task(20, "owner", 3, self.path)
        with self.assertRaises(ValueError):
            update_task(20, "unknown", db_path=self.path)


if __name__ == "__main__":
    unittest.main()
