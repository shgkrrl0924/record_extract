import sounddevice as sd
import numpy as np
import scipy.io.wavfile as wav
import threading
import time
import logging
from datetime import datetime
from src.utils import RECORDINGS_DIR

logger = logging.getLogger(__name__)

class AudioRecorder:
    def __init__(self):
        self.is_recording = False
        self.frames = []
        self.sample_rate = 16000
        self.channels = 1
        self.stream = None
        self.start_time = None
        self.filename = None
        self.queue = None
        self.live_queue = None # Queue for Live Transcriber
        self.worker_thread = None
        
        # Initialize VAD (Lazy load?)
        self.vad_processor = None

    def list_devices(self):
        """Returns a list of input devices."""
        devices = sd.query_devices()
        input_devices = [d for d in devices if d['max_input_channels'] > 0]
        return input_devices

    def start_recording(self, device_index=None):
        if self.is_recording:
            logger.warning("Already recording.")
            return
        
        # Lazy load VAD to save startup time
        if self.vad_processor is None:
            try:
                from src.vad_processor import VadProcessor
                self.vad_processor = VadProcessor(sample_rate=self.sample_rate)
            except Exception as e:
                logger.error(f"Failed to init VAD: {e}")

        self.frames = []
        self.is_recording = True
        self.start_time = datetime.now()
        timestamp = self.start_time.strftime("%Y%m%d_%H%M%S")
        self.filename = RECORDINGS_DIR / f"meeting_{timestamp}.wav"
        
        # Use a Queue for safe thread transfer
        import queue
        self.queue = queue.Queue()
        # live_queue should be set by the caller (GUI) BEFORE calling start_recording or during
        # But we'll handle it if it exists.
        
        # Start Worker Thread
        self.worker_thread = threading.Thread(target=self._process_bitstream)
        self.worker_thread.start()

        logger.info(f"Starting recording on device {device_index}...")

        def callback(indata, frames, time, status):
            if status:
                logger.warning(f"SoundDevice Status: {status}")
            data = indata.copy()
            self.queue.put(data)
            if self.live_queue:
                self.live_queue.put(data)

        try:
            self.stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                device=device_index,
                callback=callback
            )
            self.stream.start()
            logger.info("Recording stream started.")
        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            self.is_recording = False

    def _process_bitstream(self):
        """Consumer thread to filter audio."""
        while self.is_recording or not self.queue.empty():
            try:
                # Timeout to check is_recording flag periodically
                chunk = self.queue.get(timeout=0.5) 
                
                # VAD Filter
                is_speech = True
                if self.vad_processor:
                    is_speech = self.vad_processor.process_chunk(chunk)
                
                if is_speech:
                    self.frames.append(chunk)
                    
            except:
                continue

    def stop_recording(self):
        if not self.is_recording:
            return None

        logger.info("Stopping recording...")
        self.is_recording = False
        
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
            
        # Wait for worker to finish queue
        if self.worker_thread:
            self.worker_thread.join()
            
        if not self.frames:
            logger.warning("No audio recorded (or all silence).")
            # Create a silent file or return None?
            # Better to return None so pipeline doesn't crash on empty file?
            # But GUI expects a file. let's write zeros if empty but warn.
            if len(self.frames) == 0:
                 return None 

        # Concatenate all frames
        audio_data = np.concatenate(self.frames, axis=0)
        
        # Save to WAV
        wav.write(str(self.filename), self.sample_rate, audio_data)
        logger.info(f"Saved recording to {self.filename}")
        
        return str(self.filename)

    def get_current_waveform(self):
        """Returns the last chunk of audio for visualization (simple implementation)."""
        if self.frames:
            return self.frames[-1].flatten()
        return np.zeros(1024)
