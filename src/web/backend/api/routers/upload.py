from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks
import shutil
import os
import subprocess
import logging
from datetime import datetime
from src.utils import RECORDINGS_DIR
from src.web.backend.api.services import run_pipeline_background

router = APIRouter(prefix="/upload", tags=["upload"])
logger = logging.getLogger("Upload")

def convert_to_wav(input_path: str, output_path: str):
    """Converts audio/video file to WAV using ffmpeg."""
    try:
        # -y: overwrite, -vn: no video, -acodec pcm_s16le: 16-bit PCM, -ar 16000: 16kHz, -ac 1: mono
        command = [
            "ffmpeg", "-y", "-i", input_path, 
            "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", 
            output_path
        ]
        # Run ffmpeg, suppress output unless error
        subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"FFmpeg conversion failed: {e.stderr.decode()}")
        return False
    except FileNotFoundError:
        logger.error("FFmpeg not found in system PATH.")
        return False

@router.post("/")
async def upload_file(
    background_tasks: BackgroundTasks, 
    file: UploadFile = File(...),
    model_name: str = Form(None)
):
    """
    Uploads an audio/video file (MP4, WAV, MP3, WEBM, M4A).
    Converts to WAV if necessary and starts processing.
    """
    allowed_extensions = {".mp4", ".wav", ".mp3", ".webm", ".m4a"}
    ext = os.path.splitext(file.filename)[1].lower()
    
    if ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file format. Allowed: {', '.join(allowed_extensions)}")

    # Create timestamped filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Clean filename
    safe_name = os.path.splitext(file.filename)[0].replace(" ", "_")
    
    # We always aim for a wav file for processing if it's not already
    # But let's verify. The pipeline is robust if we start with a clean wav.
    
    # Save original file temporarily or permanently?
    # Let's save the original file.
    original_filename = f"upload_{timestamp}_{safe_name}{ext}"
    original_path = RECORDINGS_DIR / original_filename
    
    try:
        with open(original_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"Failed to save uploaded file: {e}")
        raise HTTPException(status_code=500, detail="Failed to save file.")

    # Determine processing path
    processing_path = original_path
    
    # If not WAV or WEBM (which we know works), let's convert to WAV to be safe
    # Actually, let's just convert EVERYTHING to 16kHz mono WAV to ensure best AI performance
    # except maybe webm if we trust it, but consistent input is better.
    
    wav_filename = f"web_meeting_{timestamp}.wav" # Standardize naming for consistency
    wav_path = RECORDINGS_DIR / wav_filename
    
    # Conversion logic
    logger.info(f"Converting {original_filename} to WAV format...")
    success = convert_to_wav(str(original_path), str(wav_path))
    
    if success:
        processing_path = wav_path
        # Optional: Remove original if strictly not needed, but users might want to keep the source.
        # os.remove(original_path) 
    else:
        logger.warning("Conversion failed or FFmpeg missing. Attempting to process original file directly.")
        # Fallback to original path, hoping pipeline handles it locally or soundfile supports it
        processing_path = original_path

    # Trigger Pipeline
    background_tasks.add_task(run_pipeline_background, str(processing_path), model_name)
    
    return {
        "status": "success", 
        "message": "File uploaded and processing started.",
        "filename": processing_path.name
    }
