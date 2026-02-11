import os
import torch
import logging
from pyannote.audio import Pipeline
from dotenv import load_dotenv
from src.utils import MODELS_DIR

load_dotenv()
logger = logging.getLogger(__name__)

class Diarizer:
    def __init__(self, auth_token=None):
        self.auth_token = auth_token or os.getenv("HUGGINGFACE_TOKEN")
        self.pipeline = None
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def load_model(self):
        if self.pipeline is not None:
            return

        if not self.auth_token:
            logger.warning("HuggingFace Token is missing. Diarization will be skipped.")
            return

        logger.info(f"Loading Diarization model on {self.device}...")
        try:
            self.pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1",
                token=self.auth_token
            )
            self.pipeline.to(self.device)
            logger.info("Diarization model loaded.")
        except Exception as e:
            logger.error(f"Failed to load Diarization model: {e}")
            raise

    def process(self, audio_path, num_speakers=None):
        if self.pipeline is None:
            self.load_model()

        logger.info(f"Starting diarization for {audio_path}...")
        try:
            # Run inference
            # min_speakers and max_speakers can be set if num_speakers is provided
            if num_speakers:
                diarization = self.pipeline(audio_path, num_speakers=num_speakers)
            else:
                diarization = self.pipeline(audio_path)

            # Map SPEAKER_00 -> unknown_1, SPEAKER_01 -> unknown_2 ...
            speaker_map = {}
            next_speaker_id = 1

            result = []
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                if speaker not in speaker_map:
                    speaker_map[speaker] = f"unknown_{next_speaker_id}"
                    next_speaker_id += 1
                
                result.append({
                    "start": turn.start,
                    "end": turn.end,
                    "speaker": speaker_map[speaker]
                })
            
            logger.info(f"Diarization complete. Found {len(result)} segments.")
            return result

        except Exception as e:
            logger.error(f"Diarization failed: {e}")
            raise

    def unload_model(self):
        if self.pipeline:
            del self.pipeline
            self.pipeline = None
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            logger.info("Diarization model unloaded.")
