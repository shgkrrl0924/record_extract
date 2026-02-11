import asyncio
import logging
import os
import json
from datetime import datetime
from typing import Optional

from src.pipeline import SequentialPipeline
from src.utils import RECORDINGS_DIR

logger = logging.getLogger("Services")

def _normalize_model_name(model_name: Optional[str] = None) -> Optional[str]:
    """Use env default when model is 'llama3' (legacy) or empty. Reduces 404 from missing model."""
    if model_name is None:
        return None
    s = str(model_name).strip()
    if not s:
        return None
    if s.lower() in ("llama3", "llama3:latest"):
        logger.info("Normalizing legacy model_name 'llama3' to None (use OLLAMA_MODEL from .env)")
        return None
    return s


async def run_pipeline_background(audio_path: str, model_name: str = None):
    """Runs the AI pipeline in a background thread/task."""
    model_name = _normalize_model_name(model_name)
    logger.info(f"Pipeline started for {os.path.basename(audio_path)}, model_name={model_name!r}")
    try:
        pipeline = SequentialPipeline()
        loop = asyncio.get_event_loop()
        # pipeline.run is synchronous, so we run it in an executor
        transcript, summary, schedule_path = await loop.run_in_executor(None, pipeline.run, audio_path, None, model_name)
        
        # Save results to sidecar JSON file
        result_path = str(audio_path).rsplit('.', 1)[0] + ".json"
        with open(result_path, "w", encoding='utf-8') as f:
            json.dump({
                "transcript": transcript,
                "summary": summary,
                "schedule_path": str(schedule_path) if schedule_path else None,
                "processed_at": datetime.now().isoformat()
            }, f, ensure_ascii=False, indent=2)
            
        logger.info(f"Processing complete and saved for {os.path.basename(audio_path)}")
    except Exception as e:
        logger.error(f"Pipeline background execution failed: {e}")
