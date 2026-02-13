import unittest

from fastapi.testclient import TestClient

from src.web.backend import main as backend_main


class _FakeDBManager:
    def __init__(self, meeting=None, rename_raises=False):
        self._meeting = meeting
        self._rename_raises = rename_raises

    def get_meeting(self, meeting_id):
        return self._meeting

    def get_segments(self, meeting_id):
        return []

    def save_segments(self, meeting_id, segments):
        return None

    def update_meeting_summary(self, meeting_id, summary):
        return True

    def rename_speaker(self, meeting_id, old_name, new_name):
        if self._rename_raises:
            raise RuntimeError("rename failed")
        return 1


class TestMeetingApiRegression(unittest.TestCase):
    def setUp(self):
        self._orig_db = backend_main.db_manager
        self._orig_vector = backend_main.vector_db
        self.client = TestClient(backend_main.app)

    def tearDown(self):
        backend_main.db_manager = self._orig_db
        backend_main.vector_db = self._orig_vector

    def test_get_transcript_returns_404_when_meeting_missing(self):
        backend_main.db_manager = _FakeDBManager(meeting=None)
        backend_main.vector_db = None

        response = self.client.get("/api/meetings/missing/transcript")
        self.assertEqual(response.status_code, 404)

    def test_patch_transcript_returns_400_when_payload_empty(self):
        backend_main.db_manager = _FakeDBManager(meeting={"id": "m1", "audio_path": "", "summary": ""})
        backend_main.vector_db = None

        response = self.client.patch("/api/meetings/m1/transcript", json={})
        self.assertEqual(response.status_code, 400)

    def test_patch_transcript_returns_404_when_meeting_missing(self):
        backend_main.db_manager = _FakeDBManager(meeting=None)
        backend_main.vector_db = None

        response = self.client.patch("/api/meetings/missing/transcript", json={"summary": "x"})
        self.assertEqual(response.status_code, 404)

    def test_rename_speaker_returns_500_when_db_not_initialized(self):
        backend_main.db_manager = None
        backend_main.vector_db = None

        response = self.client.post(
            "/api/meetings/m1/rename-speaker",
            json={"old_name": "A", "new_name": "B"},
        )
        self.assertEqual(response.status_code, 500)

    def test_rename_speaker_returns_500_on_db_error(self):
        backend_main.db_manager = _FakeDBManager(
            meeting={"id": "m1", "audio_path": "", "summary": ""},
            rename_raises=True,
        )
        backend_main.vector_db = None

        response = self.client.post(
            "/api/meetings/m1/rename-speaker",
            json={"old_name": "A", "new_name": "B"},
        )
        self.assertEqual(response.status_code, 500)


if __name__ == "__main__":
    unittest.main()
