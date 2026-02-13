# Backend Runbook

## Start
1. Activate environment: `.venv\Scripts\activate`
2. Start server: `run_web_backend.bat`
3. Confirm health: `GET http://127.0.0.1:8000/health`

Expected health:
- `status=ok`
- `vector_db=fallback`

## Smoke Check
1. Reindex: `POST http://127.0.0.1:8000/api/admin/reindex`
2. Search: `GET http://127.0.0.1:8000/api/search?q=금융 API`

Expected:
- Reindex returns `status=success`
- Search returns at least an empty list, not 5xx

## One-Command Verification
- Tests only:
  - `powershell -ExecutionPolicy Bypass -File scripts/verify_backend.ps1`
- Tests + runtime smoke:
  - `powershell -ExecutionPolicy Bypass -File scripts/verify_backend.ps1 -Smoke`

## Reindex Recovery
When search quality drops or DB changed:
1. Run `POST /api/admin/reindex`
2. Re-run `GET /api/search`
3. Check backend logs for vector errors

## DB Recovery
If SQLite I/O errors appear:
1. Run `python scripts/rebuild_sqlite_db.py`
2. Set `MEETING_DB_PATH` to produced recovered DB path
3. Restart backend and call `POST /api/admin/reindex`

## Common Failures
- `vector_db=disabled`:
  - Check `VECTOR_DB_BACKEND` and writable `data/chroma_db` path.
- 500 on `/api/admin/reindex`:
  - DB/vector not initialized, verify startup logs and `MEETING_DB_PATH`.
- `pyannote/torchcodec` warnings:
  - Only affects diarization/voiceprint audio decode path, not base API.
