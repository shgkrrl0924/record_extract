import logging
import torch
from faster_whisper import WhisperModel
from src.utils import MODELS_DIR

logger = logging.getLogger(__name__)

class Transcriber:
    def __init__(self, model_size="medium"):
        self.model_size = model_size
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.compute_type = "float16" if self.device == "cuda" else "int8"

    def load_model(self):
        if self.model is not None:
            return

        logger.info(f"Loading Whisper model ({self.model_size}) on {self.device}...")
        try:
            # download_root can be set to MODELS_DIR to cache models locally
            self.model = WhisperModel(
                self.model_size, 
                device=self.device, 
                compute_type=self.compute_type,
                download_root=MODELS_DIR
            )
            logger.info("Whisper model loaded.")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise

    def process(self, audio_path, initial_prompt=None):
        if self.model is None:
            self.load_model()

        logger.info(f"Transcribing {audio_path}...")
        try:
            segments, info = self.model.transcribe(
                audio_path, 
                beam_size=5,
                language="ko",
                vad_filter=True,
                initial_prompt=initial_prompt
            )

            result = []
            for segment in segments:
                result.append({
                    "start": segment.start,
                    "end": segment.end,
                    "text": segment.text
                })
            
            logger.info(f"Transcription complete. Found {len(result)} segments.")
            return result

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise

    def unload_model(self):
        if self.model:
            del self.model
            self.model = None
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            logger.info("Whisper model unloaded.")
