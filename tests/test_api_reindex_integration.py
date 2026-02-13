import unittest

from fastapi.testclient import TestClient

from src.web.backend import main as backend_main


class _FakeDBManager:
    def __init__(self):
        self.meetings = [{"id": "m1"}, {"id": "m2"}]
        self.segment_map = {
            "m1": [
                {"speaker": "Alice", "start_time": 0.0, "end_time": 1.0, "text": "hello"},
                {"speaker": "Bob", "start_time": 1.0, "end_time": 2.0, "text": "world"},
            ],
            "m2": [],
        }

    def get_all_meetings(self):
        return self.meetings

    def get_segments(self, meeting_id):
        return self.segment_map.get(meeting_id, [])


class _FakeVectorDB:
    def __init__(self):
        self.deleted = []
        self.added = []

    def delete_meeting(self, meeting_id):
        self.deleted.append(meeting_id)

    def add_segments(self, meeting_id, segments):
        self.added.append((meeting_id, segments))


class TestAdminReindexIntegration(unittest.TestCase):
    def setUp(self):
        self._orig_db = backend_main.db_manager
        self._orig_vector = backend_main.vector_db
        self.fake_db = _FakeDBManager()
        self.fake_vector = _FakeVectorDB()
        backend_main.db_manager = self.fake_db
        backend_main.vector_db = self.fake_vector
        self.client = TestClient(backend_main.app)

    def tearDown(self):
        backend_main.db_manager = self._orig_db
        backend_main.vector_db = self._orig_vector

    def test_admin_reindex_indexes_only_meetings_with_segments(self):
        response = self.client.post("/api/admin/reindex")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "success")
        self.assertEqual(response.json()["indexed_meetings"], 1)

        self.assertEqual(self.fake_vector.deleted, ["m1"])
        self.assertEqual(len(self.fake_vector.added), 1)
        meeting_id, segments = self.fake_vector.added[0]
        self.assertEqual(meeting_id, "m1")
        self.assertEqual(len(segments), 2)
        self.assertEqual(segments[0]["text"], "hello")

    def test_admin_reindex_returns_500_when_db_or_vector_missing(self):
        backend_main.db_manager = None
        backend_main.vector_db = self.fake_vector
        response_db_missing = self.client.post("/api/admin/reindex")
        self.assertEqual(response_db_missing.status_code, 500)

        backend_main.db_manager = self.fake_db
        backend_main.vector_db = None
        response_vector_missing = self.client.post("/api/admin/reindex")
        self.assertEqual(response_vector_missing.status_code, 500)


if __name__ == "__main__":
    unittest.main()
