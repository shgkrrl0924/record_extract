from PyQt6.QtCore import QThread, pyqtSignal
import logging
import numpy as np
from faster_whisper import WhisperModel
import os

logger = logging.getLogger(__name__)

class LiveTranscriber(QThread):
    partial_transcript = pyqtSignal(str)
    
    def __init__(self, queue):
        super().__init__()
        self.queue = queue # Queue from AudioRecorder
        self.running = True
        self.model = None
        self.accumulated_audio = np.array([], dtype=np.float32)
        # Parameters
        self.model_size = "tiny" # Use tiny for speed
        self.process_interval = 3.0 # Process every 3 seconds of audio
        
    def run(self):
        try:
            logger.info(f"Loading Live Whisper Model ({self.model_size})...")
            # Run on CPU for live to avoid fighting with Diarization GPU usage if any
            # Or use cuda if available and capable
            device = "cuda" if os.getenv("CUDA_VISIBLE_DEVICES") else "cpu"
            self.model = WhisperModel(self.model_size, device=device, compute_type="int8")
            logger.info("Live Whisper Model Loaded.")
            
            while self.running:
                # Get data from queue safely
                if not self.queue.empty():
                    chunk = self.queue.get()
                    if len(chunk) > 0:
                        # Chunk is (N, 1) or (N,)
                        chunk = chunk.flatten().astype(np.float32)
                        self.accumulated_audio = np.concatenate((self.accumulated_audio, chunk))
                
                # Check if we have enough audio to process
                # Sample rate 16000 * 3 seconds = 48000 samples
                if len(self.accumulated_audio) >= 16000 * self.process_interval:
                    self.transcribe_chunk()
                
                self.msleep(100) # Sleep 100ms
                
        except Exception as e:
            logger.error(f"Live Transcriber Error: {e}")

    def transcribe_chunk(self):
        try:
            # Transcribe current buffer
            segments, _ = self.model.transcribe(self.accumulated_audio, language="ko", beam_size=1)
            
            text = " ".join([s.text for s in segments])
            if text.strip():
                self.partial_transcript.emit(text)
                
            # Keep only last 1 second context to overlap? 
            # Or just clear? For simple live view, clearing might be easier but context is lost.
            # Let's keep last 0.5s for continuity or just clear for now to avoid duplication loops.
            # Ideally we use a sliding window but that's complex.
            # Simple approach: Transcribe, emit, clear.
            self.accumulated_audio = np.array([], dtype=np.float32)
            
        except Exception as e:
            logger.error(f"Transcription Step Error: {e}")

    def stop(self):
        self.running = False
        self.wait()
