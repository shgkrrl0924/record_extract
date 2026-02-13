# Reindex Runtime Stability Design

## Goal
- Ensure `/api/admin/reindex` never fails when fallback vector index files are temporarily locked on Windows.
- Preserve current behavior for Chroma and fallback backends.

## Scope
- `src/vector_db.py`
- `tests/test_vector_db_runtime.py`

## Inputs / Outputs
- Input: meeting segments indexed in fallback backend.
- Output: delete/reindex operations complete without raising on stale `.npy` unlink failures.

## State Changes
- Fallback index JSON remains authoritative.
- If stale embedding file deletion fails, operation continues and warning is logged.

## Failure Modes
- Windows file lock on `fallback_embeddings.npy` during `_save_fallback`.
- Chroma unavailable and fallback backend active.

## Validation Strategy
- Add regression test:
  - force fallback mode
  - create index data
  - monkeypatch `Path.unlink` to raise `PermissionError`
  - call `delete_meeting`
  - verify no exception and documents removed

## Improvement Opportunities
- Add API-level integration test for `/api/admin/reindex` with injected mock DB/vector objects.
- Add retry-backoff for locked file delete in fallback save path.
- Add startup health detail for fallback file lock warnings count.

## Deferred Improvements
- API-level reindex integration test
- Retry-backoff for locked file delete
- Health warning counters

