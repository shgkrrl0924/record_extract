from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import os
import logging
import asyncio
from datetime import datetime
from src.pipeline import SequentialPipeline
from src.utils import RECORDINGS_DIR

from src.web.backend.api.services import run_pipeline_background

router = APIRouter(tags=["stream"])
logger = logging.getLogger("WebSocket")

@router.websocket("/ws/audio")
async def audio_stream(websocket: WebSocket):
    await websocket.accept()
    logger.info("Client connected to audio stream")
    
    # Create unique filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"web_meeting_{timestamp}.webm"
    audio_path = RECORDINGS_DIR / filename
    
    # Open file for writing binary chunks
    try:
        with open(audio_path, "wb") as f:
            while True:
                data = await websocket.receive_bytes()
                f.write(data)
    except WebSocketDisconnect:
        logger.info(f"Client disconnected. Processing recording: {filename}")
        # Trigger Pipeline in a separate task
        asyncio.create_task(run_pipeline_background(str(audio_path), None))
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        # Check if file is too small (e.g. empty recording)
        if audio_path.exists() and os.path.getsize(audio_path) < 1024:
            logger.warning(f"Recording too short, deleting: {filename}")
            os.remove(audio_path)
