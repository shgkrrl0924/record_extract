import sys
import os
import sqlite3
import json
from datetime import datetime
from fastapi import FastAPI, HTTPException, Depends, Query, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, Dict, Any
import logging
from pathlib import Path
from pydantic import BaseModel
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Import our new modules
from src.database import DatabaseManager
from src.vector_db import VectorDB
from src.meeting_service import MeetingService
from src.summarizer import Summarizer
from src.pipeline import SequentialPipeline
from src.utils import setup_logging, generate_waveform
from src.web.backend.api.routers.upload import router as upload_router
from src.web.backend.api.routers.settings import router as settings_router
from src.web.backend.api.services import run_pipeline_background

# Initialize Logging
setup_logging()
logger = logging.getLogger("backend")

# Fix MIME types for Windows
import mimetypes
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")

print("--- Backend Server Initializing ---")

# Constants
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
DATA_DIR = BASE_DIR / "data"
VECTOR_DB_PATH = DATA_DIR / "chroma_db"

def _is_sqlite_usable(db_path: Path) -> bool:
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode = OFF")
        cur.fetchone()
        cur.execute("CREATE TABLE IF NOT EXISTS __probe (x INTEGER)")
        cur.execute("DROP TABLE __probe")
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False

def _select_db_path() -> Path:
    env_path = os.getenv("MEETING_DB_PATH")
    if env_path:
        return Path(env_path)

    primary = DATA_DIR / "meeting_db.sqlite"
    recovered = DATA_DIR / "meeting_db_recovered.sqlite"
    if _is_sqlite_usable(primary):
        return primary
    recovered_candidates = sorted(
        DATA_DIR.glob("meeting_db_recovered_*.sqlite"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for candidate in recovered_candidates:
        if _is_sqlite_usable(candidate):
            return candidate
    if _is_sqlite_usable(recovered):
        return recovered
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return DATA_DIR / f"meeting_db_recovered_{ts}.sqlite"

DB_PATH = _select_db_path()
os.environ["MEETING_DB_PATH"] = str(DB_PATH)

print(f"BASE_DIR: {BASE_DIR}")
print(f"DB_PATH: {DB_PATH}")

# Initialize Managers
def _bootstrap_vector_index():
    if not db_manager or not vector_db:
        return
    if vector_db.has_indexed_data():
        return
    try:
        meetings = db_manager.get_all_meetings()
        indexed = 0
        for m in meetings:
            segs = db_manager.get_segments(m["id"])
            if not segs:
                continue
            normalized = [
                {
                    "speaker": s.get("speaker", "Unknown"),
                    "start": s.get("start_time", 0.0),
                    "end": s.get("end_time", 0.0),
                    "text": s.get("text", ""),
                }
                for s in segs
            ]
            vector_db.add_segments(m["id"], normalized)
            indexed += 1
        logger.info(f"Vector index bootstrap finished. indexed_meetings={indexed}")
    except Exception as e:
        logger.error(f"Vector index bootstrap failed: {e}")

def _backfill_segments_from_sidecars():
    if not db_manager:
        return
    updated = 0
    try:
        meetings = db_manager.get_all_meetings()
    except Exception as e:
        logger.error(f"Sidecar backfill skipped: {e}")
        return

    for m in meetings:
        meeting_id = m.get("id")
        if not meeting_id:
            continue
        try:
            if db_manager.get_segments(meeting_id):
                continue
        except Exception:
            continue

        audio_path = m.get("audio_path")
        if not audio_path:
            continue
        sidecar_path = Path(audio_path).with_suffix(".json")
        if not sidecar_path.exists():
            continue

        try:
            payload = json.loads(sidecar_path.read_text(encoding="utf-8"))
        except Exception:
            continue

        transcript = payload.get("transcript")
        if not isinstance(transcript, list) or not transcript:
            continue

        normalized = []
        for seg in transcript:
            normalized.append(
                {
                    "speaker": seg.get("speaker", "Unknown"),
                    "start": float(seg.get("start", seg.get("start_time", 0.0)) or 0.0),
                    "end": float(seg.get("end", seg.get("end_time", 0.0)) or 0.0),
                    "text": seg.get("text", ""),
                }
            )

        try:
            db_manager.save_segments(meeting_id, normalized)
            summary = payload.get("summary")
            if summary:
                db_manager.update_meeting_summary(meeting_id, summary)
            if vector_db:
                vector_db.delete_meeting(meeting_id)
                vector_db.add_segments(meeting_id, normalized)
            updated += 1
        except Exception as e:
            logger.error(f"Backfill failed for {meeting_id}: {e}")

    logger.info(f"Sidecar backfill complete. updated_meetings={updated}")

try:
    db_manager = DatabaseManager(DB_PATH)
    # Lazy load vector db or load on startup? 
    # Loading on startup to ensure it works.
    vector_db = VectorDB(VECTOR_DB_PATH)
    _backfill_segments_from_sidecars()
    _bootstrap_vector_index()
except Exception as e:
    logger.error(f"Failed to initialize databases: {e}")
    # We might want to exit or continue with limited functionality
    # For now, let's continue but some endpoints might fail
    db_manager = None
    vector_db = None

meeting_service = MeetingService(db_manager, vector_db) if db_manager else None

app = FastAPI(title="Secure Local Meeting AI - Dashboard API")

# Force JS MIME type middleware (Windows Fix)
@app.middleware("http")
async def force_mime_type(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.endswith(".js"):
        response.headers["content-type"] = "application/javascript"
    elif request.url.path.endswith(".css"):
        response.headers["content-type"] = "text/css"
    return response

# WebSocket Manager (lazy init to avoid heavy model load during import/test)
stream_manager = None

@app.websocket("/ws/transcribe")
async def websocket_endpoint(websocket: WebSocket):
    global stream_manager
    if stream_manager is None:
        from src.web.backend.stream_handler import StreamManager
        stream_manager = StreamManager()
    await stream_manager.handle_stream(websocket)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers that are used by the web frontend.
app.include_router(upload_router, prefix="/api")
app.include_router(settings_router, prefix="/api")

# Models
class RenameMeetingRequest(BaseModel):
    new_name: str

class MeetingSummary(BaseModel):
    id: str
    title: str
    date: str
    duration: float
    summary: Optional[str] = ""
    filename: str
    created_at: float
    size: int

class MeetingDetail(MeetingSummary):
    transcript: List[Dict[str, Any]] = []
    audio_path: str

class SearchResult(BaseModel):
    meeting_id: str
    speaker: str
    text: str
    score: float
    date: str
    title: str

class SaveTranscriptRequest(BaseModel):
    transcript: Optional[List[Dict[str, Any]]] = None
    summary: Optional[str] = None

class ProcessRequest(BaseModel):
    audio_path: str
    model_name: Optional[str] = None

class EnrollSpeakerRequest(BaseModel):
    name: str
    audio_path: str

# Endpoints
@app.get("/")
def read_root():
    return {"status": "online", "message": "Meeting Assistant API is running"}

@app.get("/health")
def health_check():
    vector_status = "disabled"
    if vector_db:
        if getattr(vector_db, "client", None):
            vector_status = "connected"
        elif getattr(vector_db, "backend", None) == "fallback":
            vector_status = "fallback"
    return {
        "status": "ok",
        "database": "connected" if db_manager else "error",
        "vector_db": vector_status
    }

@app.post("/api/process")
async def process_audio(request: ProcessRequest):
    audio_path = Path(request.audio_path)
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found")

    await run_pipeline_background(str(audio_path), request.model_name)
    return {"status": "success", "message": "Processing complete"}

@app.post("/api/admin/reindex")
def admin_reindex():
    if not db_manager or not vector_db:
        raise HTTPException(status_code=500, detail="Database or vector index not initialized")

    meetings = db_manager.get_all_meetings()
    indexed = 0
    for m in meetings:
        segs = db_manager.get_segments(m["id"])
        if not segs:
            continue
        normalized = [
            {
                "speaker": s.get("speaker", "Unknown"),
                "start": s.get("start_time", 0.0),
                "end": s.get("end_time", 0.0),
                "text": s.get("text", ""),
            }
            for s in segs
        ]
        vector_db.delete_meeting(m["id"])
        vector_db.add_segments(m["id"], normalized)
        indexed += 1
    return {"status": "success", "indexed_meetings": indexed}

@app.get("/api/speakers")
def list_speakers():
    voiceprints_dir = DATA_DIR / "voiceprints"
    if not voiceprints_dir.exists():
        return {"speakers": []}

    speakers = sorted([p.stem for p in voiceprints_dir.glob("*.npy")])
    return {"speakers": speakers}

@app.post("/api/speakers/enroll")
def enroll_speaker(request: EnrollSpeakerRequest):
    if not Path(request.audio_path).exists():
        raise HTTPException(status_code=404, detail="Audio file not found")

    from src.voiceprint_manager import VoiceprintManager
    manager = VoiceprintManager()
    ok = manager.enroll_speaker(request.name, request.audio_path)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to enroll speaker")
    return {"status": "success", "name": request.name}

@app.get("/api/meetings", response_model=List[MeetingSummary])
def list_meetings():
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    meetings = db_manager.get_all_meetings()
    response = []
    
    for m in meetings:
        # Calculate size from audio file
        size = 0
        if m['audio_path'] and Path(m['audio_path']).exists():
            size = Path(m['audio_path']).stat().st_size
            
        # Convert date to timestamp for frontend
        try:
            # Try parsing ISO format
            dt = datetime.fromisoformat(m['date'])
            timestamp = dt.timestamp()
        except ValueError:
            # Fallback for other formats or current time
            timestamp = 0.0
            
        response.append(MeetingSummary(
            id=m['id'],
            title=m['title'],
            date=m['date'],
            duration=m['duration'],
            summary=m['summary'],
            filename=m['id'], # Frontend uses filename as ID
            created_at=timestamp,
            size=size
        ))
        
    return response

@app.get("/api/meetings/{meeting_id}", response_model=MeetingDetail)
def get_meeting(meeting_id: str):
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")
        
    meeting = db_manager.get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
        
    # Get segments
    segments = db_manager.get_segments(meeting_id)
    
    # Calculate size
    size = 0
    if meeting['audio_path'] and Path(meeting['audio_path']).exists():
        size = Path(meeting['audio_path']).stat().st_size

    # Timestamp
    try:
        dt = datetime.fromisoformat(meeting['date'])
        timestamp = dt.timestamp()
    except ValueError:
        timestamp = 0.0

    return MeetingDetail(
        id=meeting['id'],
        title=meeting['title'],
        date=meeting['date'],
        duration=meeting['duration'],
        summary=meeting['summary'],
        transcript=segments,
        audio_path=meeting['audio_path'],
        filename=meeting['id'],
        created_at=timestamp,
        size=size
    )

@app.delete("/api/meetings/{meeting_id}")
def delete_meeting(meeting_id: str):
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")
        
    # Delete from SQLite
    success_db = db_manager.delete_meeting(meeting_id)
    
    # Delete from VectorDB
    if vector_db:
        vector_db.delete_meeting(meeting_id)
        
    if success_db:
        return {"status": "success", "message": f"Deleted meeting {meeting_id}"}
    else:
        raise HTTPException(status_code=500, detail="Failed to delete meeting")

@app.post("/api/meetings/{meeting_id}/rename")
def rename_meeting(meeting_id: str, body: RenameMeetingRequest):
    if not meeting_service:
        raise HTTPException(status_code=500, detail="Service not initialized")
        
    success, result = meeting_service.rename_meeting(meeting_id, body.new_name)
    
    if success:
        return {"status": "success", "new_id": result}
    else:
        raise HTTPException(status_code=400, detail=result)

@app.get("/api/search", response_model=List[SearchResult])
def search_meetings(q: str, limit: int = 5):
    if not vector_db or not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")
        
    results = vector_db.search(q, n_results=limit)
    
    response = []
    if results and results['ids']:
        # Results structure: {'ids': [['id1', ...]], 'metadatas': [[{'meeting_id':...}, ...]], 'documents': ...}
        ids = results['ids'][0]
        metadatas = results['metadatas'][0]
        documents = results['documents'][0]
        distances = results['distances'][0] if 'distances' in results else [0]*len(ids)
        
        for i, _ in enumerate(ids):
            meta = metadatas[i]
            meeting_id = meta['meeting_id']
            
            # Fetch meeting details for title/date
            meeting = db_manager.get_meeting(meeting_id)
            if not meeting:
                continue
                
            response.append(SearchResult(
                meeting_id=meeting_id,
                speaker=meta['speaker'],
                text=documents[i],
                score=1.0 - distances[i], # Approx similarity
                date=meeting['date'],
                title=meeting['title']
            ))
            
    return response

@app.get("/api/stats")
def get_stats():
    if not db_manager:
        return {"total_meetings": 0, "total_hours": 0, "recent_activity": "Inactive"}
        
    meetings = db_manager.get_all_meetings()
    total_count = len(meetings)
    total_duration = sum([m['duration'] for m in meetings])
    
    return {
        "total_meetings": total_count,
        "total_hours": round(total_duration / 3600, 2),
        "recent_activity": "Active" if total_count > 0 else "Inactive"
    }

# Serve Frontend
# Serve Frontend
frontend_path = BASE_DIR / "src" / "web" / "frontend"
dist_path = frontend_path / "dist"

# Mount /assets from dist (Vite build output)
if (dist_path / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(dist_path / "assets")), name="assets")

# Mount /static/recordings for audio playback
RECORDINGS_DIR = DATA_DIR / "recordings"
if not RECORDINGS_DIR.exists():
    RECORDINGS_DIR.mkdir(parents=True)
app.mount("/static/recordings", StaticFiles(directory=str(RECORDINGS_DIR)), name="recordings")

@app.get("/dashboard")
def read_dashboard():
    # Prefer built files
    if (dist_path / "index.html").exists():
        return FileResponse(str(dist_path / "index.html"))
    
    # Fallback to source (dev mode)
    return FileResponse(str(frontend_path / "index.html"))
    
    # Fallback for React Router (SPA)
    # We might need to serve index.html for unknown routes if we want full SPA support
    # But for now let's keep it simple.

class TranscriptResponse(BaseModel):
    transcript: List[Dict[str, Any]]
    summary: str
    audio_filename: str

@app.get("/api/meetings/{meeting_id}/transcript", response_model=TranscriptResponse)
def get_transcript(meeting_id: str):
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")
        
    meeting = db_manager.get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
        
    segments = db_manager.get_segments(meeting_id)
    
    # Extract filename from audio_path
    audio_filename = ""
    if meeting['audio_path']:
        audio_filename = Path(meeting['audio_path']).name
        
    return TranscriptResponse(
        transcript=segments,
        summary=meeting['summary'] or "",
        audio_filename=audio_filename
    )

def _normalize_segments_for_db(transcript: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    normalized = []
    for seg in transcript:
        normalized.append({
            "speaker": seg.get("speaker", "Unknown"),
            "start": float(seg.get("start", seg.get("start_time", 0.0)) or 0.0),
            "end": float(seg.get("end", seg.get("end_time", 0.0)) or 0.0),
            "text": seg.get("text", ""),
        })
    return normalized

def _segments_to_full_text(segments: List[Dict[str, Any]]) -> str:
    return "\n".join(
        [f"[Segment {i}][{s.get('speaker', 'Unknown')}]: {s.get('text', '')}" for i, s in enumerate(segments)]
    )

def _update_meeting_summary(meeting_id: str, summary: str) -> None:
    if not db_manager:
        return
    updated = db_manager.update_meeting_summary(meeting_id, summary)
    if not updated:
        logger.warning(f"Summary update skipped or meeting missing: {meeting_id}")

@app.patch("/api/meetings/{meeting_id}/transcript")
def save_transcript(meeting_id: str, body: SaveTranscriptRequest):
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")
    if body.transcript is None and body.summary is None:
        raise HTTPException(status_code=400, detail="At least one of 'transcript' or 'summary' is required.")

    meeting = db_manager.get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    latest_segments = None
    auto_summary = None

    if body.transcript is not None:
        normalized = _normalize_segments_for_db(body.transcript)
        db_manager.save_segments(meeting_id, normalized)
        latest_segments = normalized
        if vector_db:
            vector_db.delete_meeting(meeting_id)
            vector_db.add_segments(meeting_id, normalized)
        if body.summary is None:
            try:
                auto_summary = Summarizer().process(_segments_to_full_text(normalized))
                _update_meeting_summary(meeting_id, auto_summary)
            except Exception as e:
                logger.error(f"Auto re-summarization failed on transcript save: {e}")

    if body.summary is not None:
        _update_meeting_summary(meeting_id, body.summary)
        auto_summary = body.summary

    return {"status": "success", "summary": auto_summary, "segments": len(latest_segments or [])}

class RenameSpeakerRequest(BaseModel):
    old_name: str
    new_name: str



# ... (rest of imports)

@app.get("/api/meetings/{meeting_id}/waveform")
def get_waveform(meeting_id: str):
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    meeting = db_manager.get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
        
    # Generate real waveform if audio exists
    waveform_data = []
    duration = meeting['duration']
    
    if meeting['audio_path'] and Path(meeting['audio_path']).exists():
        waveform_data, calc_duration = generate_waveform(meeting['audio_path'], n_points=200)
        if duration == 0:
            duration = calc_duration

    return {
        "data": waveform_data,
        "duration": duration
    }

@app.post("/api/meetings/{meeting_id}/rename-speaker")
def rename_speaker(meeting_id: str, body: RenameSpeakerRequest):
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")
    if body.old_name == body.new_name:
        return {"status": "success", "summary": None, "message": "No-op rename"}

    try:
        db_manager.rename_speaker(meeting_id, body.old_name, body.new_name)
    except Exception as e:
        logger.error(f"Failed to rename speaker: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    # Keep vector index in sync after speaker rename.
    if vector_db:
        segments = db_manager.get_segments(meeting_id)
        normalized = _normalize_segments_for_db(segments)
        vector_db.delete_meeting(meeting_id)
        vector_db.add_segments(meeting_id, normalized)

    # Refresh summary after speaker correction.
    refreshed_summary = None
    try:
        segments = db_manager.get_segments(meeting_id)
        refreshed_summary = Summarizer().process(_segments_to_full_text(segments))
        _update_meeting_summary(meeting_id, refreshed_summary)
    except Exception as e:
        logger.error(f"Auto re-summarization failed on speaker rename: {e}")

    return {"status": "success", "summary": refreshed_summary}

@app.post("/api/meetings/{meeting_id}/diarize")
def diarize_meeting(meeting_id: str):
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")

    meeting = db_manager.get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    if not meeting.get("audio_path") or not Path(meeting["audio_path"]).exists():
        raise HTTPException(status_code=404, detail="Audio file not found")

    segments = db_manager.get_segments(meeting_id)
    if not segments:
        raise HTTPException(status_code=400, detail="No transcript found to diarize")

    transcript_segments = _normalize_segments_for_db(segments)
    try:
        from src.diarizer import Diarizer
        diarizer = Diarizer()
        diarization_segments = diarizer.process_audio(meeting["audio_path"])
        aligned = SequentialPipeline().align_transcription(transcript_segments, diarization_segments)
        db_manager.save_segments(meeting_id, aligned)
        if vector_db:
            vector_db.delete_meeting(meeting_id)
            vector_db.add_segments(meeting_id, aligned)
    except Exception as e:
        logger.error(f"Diarization failed: {e}")
        raise HTTPException(status_code=500, detail=f"Diarization failed: {e}")

    return {"status": "success", "segments": len(aligned)}

@app.post("/api/meetings/{meeting_id}/re-summarize")
def re_summarize(meeting_id: str, model_name: Optional[str] = None):
    if not db_manager:
        raise HTTPException(status_code=500, detail="Database not initialized")

    meeting = db_manager.get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    segments = db_manager.get_segments(meeting_id)
    if not segments:
        raise HTTPException(status_code=400, detail="No transcript to summarize.")

    full_text = _segments_to_full_text(segments)
    summary = Summarizer(model_name=model_name).process(full_text)
    _update_meeting_summary(meeting_id, summary)

    return {"status": "success", "summary": summary}

def kill_process_on_port(port: int):
    """Kills the process listening on the specified port (Windows)."""
    import subprocess
    try:
        # Find PID
        cmd = f"netstat -ano | findstr :{port}"
        output = subprocess.check_output(cmd, shell=True).decode()
        lines = output.strip().split('\n')
        for line in lines:
            parts = line.strip().split()
            # Look for LISTENING state
            if len(parts) >= 5 and 'LISTENING' in parts:
                pid = parts[-1]
                if pid != "0":
                    print(f"Killing blocking process {pid} on port {port}...")
                    subprocess.run(f"taskkill /F /PID {pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

if __name__ == "__main__":
    import uvicorn
    
    # Auto-kill existing process on port 8000
    kill_process_on_port(8000)
    
    print("Starting server on http://localhost:8000")
    print("Dashboard: http://localhost:8000/dashboard")
    uvicorn.run(app, host="0.0.0.0", port=8000)
