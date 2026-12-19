import os
import tempfile
import unittest

from task_store import create_task, get_task, update_task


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

    def test_invalid_status_is_rejected(self):
        create_task(20, "owner", 3, self.path)
        with self.assertRaises(ValueError):
            update_task(20, "unknown", db_path=self.path)


if __name__ == "__main__":
    unittest.main()
