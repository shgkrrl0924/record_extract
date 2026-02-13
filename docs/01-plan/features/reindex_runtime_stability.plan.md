# Reindex Runtime Stability Plan

Task 1:
- File: `docs/02-design/features/reindex_runtime_stability.design.md`
- Purpose: Capture approved design and deferred improvements for runtime stability patch.
- Full Code: Design document content as committed in this change.
- Verification: `rg -n "Reindex Runtime Stability Design" docs/02-design/features/reindex_runtime_stability.design.md`
- Expected Result: Design doc exists and contains scope/validation/deferred sections.

Task 2:
- File: `tests/test_vector_db_runtime.py`
- Purpose: Add regression test to prove fallback delete path tolerates locked embedding file.
- Full Code:
```python
from pathlib import Path

from src.vector_db import VectorDB


def test_fallback_delete_meeting_tolerates_locked_embedding_file(tmp_path, monkeypatch):
    db = VectorDB(tmp_path / "chroma_db")
    db.backend = "fallback"
    db.client = None
    db.collection = None

    segments = [
        {"speaker": "A", "start": 0.0, "end": 1.0, "text": "alpha"},
        {"speaker": "B", "start": 1.0, "end": 2.0, "text": "beta"},
    ]
    db.add_segments("m1", segments)

    db.embeddings = None

    original_unlink = Path.unlink

    def locked_unlink(self, *args, **kwargs):
        if self == db.npy_path:
            raise PermissionError("locked by another process")
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", locked_unlink)

    db.delete_meeting("m1")

    assert db.documents == []
```
- Verification: `python -m pytest tests/test_vector_db_runtime.py -q`
- Expected Result: Test passes; no exception raised from `delete_meeting`.

