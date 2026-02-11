import sys
import os
import numpy as np
import scipy.io.wavfile as wav
import logging
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from src.transcriber import Transcriber

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TestSTT")

def create_dummy_audio(filename, duration=3):
    rate = 16000
    t = np.linspace(0, duration, rate * duration)
    # Generate a simple 440Hz tone
    data = (np.sin(2 * np.pi * 440 * t) * 32767).astype(np.int16)
    wav.write(filename, rate, data)
    return filename

def test_stt():
    filename = "temp_test_stt.wav"
    create_dummy_audio(filename)
    
    try:
        logger.info("Initializing Transcriber...")
        transcriber = Transcriber(model_size="tiny") # Use tiny for fast test
        
        logger.info("Running Transcription...")
        result = transcriber.process(filename)
        
        logger.info(f"Transcription Result: {result}")
        logger.info("TEST PASSED: Model loaded and ran (even if output is empty/garbage for sine wave).")
        
    except Exception as e:
        logger.error(f"TEST FAILED: {e}")
    finally:
        if os.path.exists(filename):
            os.remove(filename)

if __name__ == "__main__":
    test_stt()
