@echo off
REM Run the web backend using the project's virtual environment (has ollama installed)
cd /d "%~dp0"
set VECTOR_DB_BACKEND=fallback
.venv\Scripts\python -m uvicorn src.web.backend.main:app --host 0.0.0.0 --port 8000
