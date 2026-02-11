import torch
import numpy as np
import logging

logger = logging.getLogger(__name__)

class VadProcessor:
    def __init__(self, sample_rate=16000, threshold=0.5, min_silence_duration_ms=500):
        self.sample_rate = sample_rate
        self.threshold = threshold
        self.min_silence_samples = min_silence_duration_ms * sample_rate / 1000
        
        self.model = None
        self.utils = None
        
        # Buffer for VAD input (needs 512 samples for 16k)
        self.buffer = np.array([], dtype=np.float32)
        self.window_size_samples = 512 # 32ms at 16k
        
        # State
        self.is_speech = False
        self.silence_counter = 0
        self.hangover = True # Initially record to capture start? Or wait for speech? 
                             # Strategy: Wait for speech.
                             
        self.load_model()

    def load_model(self):
        try:
            # Load Silero VAD from Torch Hub
            self.model, utils = torch.hub.load(
                repo_or_dir='snakers4/silero-vad',
                model='silero_vad',
                force_reload=False,
                onnx=False
            )
            self.model.eval()
            logger.info("Silero VAD model loaded.")
        except Exception as e:
            logger.error(f"Failed to load VAD model: {e}")
            self.model = None

    def process_chunk(self, audio_chunk):
        """
        Input: Numpy array (float32).
        Output: Boolean (True = keep, False = drop).
        """
        if self.model is None:
            return True # Falback

        # Flatten if needed (sounddevice might give (N, 1))
        if len(audio_chunk.shape) > 1:
            audio_chunk = audio_chunk.flatten()

        # Append to buffer
        self.buffer = np.concatenate((self.buffer, audio_chunk))
        
        speech_prob = 0.0
        
        # Process in windows of 512
        while len(self.buffer) >= self.window_size_samples:
            window = self.buffer[:self.window_size_samples]
            self.buffer = self.buffer[self.window_size_samples:]
            
            # Convert to Tensor (1, 512)
            tensor = torch.from_numpy(window).reshape(1, -1)
            
            with torch.no_grad():
                prob = self.model(tensor, self.sample_rate).item()
                speech_prob = max(speech_prob, prob)
                
        # Simple Logic: If ANY window in this chunk had speech > threshold, keep chunk.
        # This is coarse but safe.
        if speech_prob > self.threshold:
            self.silence_counter = 0
            self.is_speech = True
            return True
        else:
            # Silence
            if self.is_speech:
                # Hangover period
                self.silence_counter += len(audio_chunk)
                if self.silence_counter < self.min_silence_samples:
                    return True
                else:
                    self.is_speech = False
                    return False
            else:
                return False
