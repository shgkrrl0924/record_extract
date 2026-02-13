import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.vector_db import VectorDB


class TestVectorDBRuntime(unittest.TestCase):
    def test_backend_preference_fallback_skips_chroma(self):
        test_root = Path(tempfile.mkdtemp(prefix="vector_db_test_", dir="data"))
        try:
            with patch.object(VectorDB, "_ensure_embedder", lambda self: None):
                db = VectorDB(test_root / "chroma_db", backend_preference="fallback")
            self.assertEqual(db.backend, "fallback")
            self.assertIsNone(db.client)
            self.assertIsNone(db.collection)
        finally:
            shutil.rmtree(test_root, ignore_errors=True)

    def test_fallback_delete_meeting_tolerates_locked_embedding_file(self):
        test_root = Path(tempfile.mkdtemp(prefix="vector_db_test_", dir="data"))
        try:
            db = VectorDB(test_root / "chroma_db")
            db.backend = "fallback"
            db.client = None
            db.collection = None

            segments = [
                {"speaker": "A", "start": 0.0, "end": 1.0, "text": "alpha"},
                {"speaker": "B", "start": 1.0, "end": 2.0, "text": "beta"},
            ]
            db.add_segments("m1", segments)

            # Force stale-file deletion path in _save_fallback().
            db.embeddings = None
            db.npy_path.write_bytes(b"stale")

            original_unlink = Path.unlink

            def locked_unlink(path_obj, *args, **kwargs):
                if path_obj == db.npy_path:
                    raise PermissionError("locked by another process")
                return original_unlink(path_obj, *args, **kwargs)

            Path.unlink = locked_unlink
            try:
                # Must not raise even when npy unlink fails.
                db.delete_meeting("m1")
            finally:
                Path.unlink = original_unlink

            self.assertEqual(db.documents, [])
        finally:
            shutil.rmtree(test_root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
