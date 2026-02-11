from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("FastAPI")

# Validate ollama is available at startup (required for summarization)
try:
    import ollama  # noqa: F401
except ImportError:
    logger.warning(
        "Module 'ollama' not found. Summarization will fail. "
        "Install with: pip install ollama (or run with project venv: .venv\\Scripts\\python -m uvicorn ...)"
    )

app = FastAPI(title="Local Meeting AI API", version="0.1.0")

# CORS Middleware (Allow React Dev Server)
origins = [
    "http://localhost:5173", # Vite default
    "http://127.0.0.1:5173",
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from src.web.backend.api.routers import meetings, settings, stream, search, upload

app.include_router(meetings.router)
app.include_router(settings.router)
app.include_router(stream.router)
app.include_router(search.router)
app.include_router(upload.router)

from fastapi.staticfiles import StaticFiles
from src.utils import RECORDINGS_DIR

app.mount("/static/recordings", StaticFiles(directory=RECORDINGS_DIR), name="recordings")

@app.get("/")
async def root():
    return {"message": "Local Meeting AI Backend is Running", "status": "ok"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    def kill_process_on_port(port):
        import subprocess
        import time
        try:
            # Find process ID using netstat
            # Windows only implementation
            result = subprocess.run(
                ['netstat', '-ano'], 
                capture_output=True, 
                text=True
            )
            lines = result.stdout.splitlines()
            pids = set()
            for line in lines:
                if f":{port}" in line and "LISTENING" in line:
                    parts = line.split()
                    if len(parts) >= 5:
                        pid = parts[-1]
                        if pid != "0":
                            pids.add(pid)
            
            if not pids:
                return

            print(f"Port {port} is in use by PID(s): {', '.join(pids)}. Killing...")
            
            for pid in pids:
                subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True)
                print(f"Killed process {pid}")
            
            # Give OS a moment to release the port
            time.sleep(1)
                
        except Exception as e:
            print(f"Error checking/killing port {port}: {e}")

    kill_process_on_port(8000)
    
    import uvicorn
    # Run on 0.0.0.0 to allow LAN access (secured by firewall/network)
    uvicorn.run(app, host="0.0.0.0", port=8000)
