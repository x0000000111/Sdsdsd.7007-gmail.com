import json
import tempfile
import unittest
from pathlib import Path

from tools.saada_local_queue import load, save


class LocalQueueTests(unittest.TestCase):
    def test_missing_queue_starts_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue.json"
            self.assertEqual(load(path), [])

    def test_save_and_load_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "queue.json"
            items = [{
                "id": "task-1",
                "text": "Review locally",
                "status": "pending",
                "created_at": "2026-12-02T00:00:00+00:00",
                "completed_at": None,
            }]
            save(path, items)
            self.assertEqual(load(path), items)
            self.assertTrue(path.exists())
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_non_list_queue_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue.json"
            path.write_text(json.dumps({"unexpected": "object"}), encoding="utf-8")
            with self.assertRaises(SystemExit):
                load(path)

    def test_corrupt_json_is_not_silently_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue.json"
            path.write_text("{broken", encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                load(path)


if __name__ == "__main__":
    unittest.main()
