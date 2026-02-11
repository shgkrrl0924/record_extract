import sys
import os
import time
import logging
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from src.audio_recorder import AudioRecorder

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TestAudio")

def test_recorder():
    recorder = AudioRecorder()
    
    # Check devices
    devices = recorder.list_devices()
    logger.info(f"Devices found: {len(devices)}")
    for i, d in enumerate(devices):
        logger.info(f"{i}: {d['name']}")
    
    # Start Recording
    print("\n--- Starting 5s Recording Test ---")
    recorder.start_recording()
    
    time.sleep(5)
    
    # Stop Recording
    filename = recorder.stop_recording()
    print(f"--- Recording Stopped. File: {filename} ---")
    
    if filename and os.path.exists(filename):
        size = os.path.getsize(filename)
        logger.info(f"File created successfully. Size: {size} bytes")
        if size > 1000:
            logger.info("TEST PASSED: Audio file seems valid.")
        else:
            logger.error("TEST FAILED: File is too small (empty?).")
    else:
        logger.error("TEST FAILED: File not found.")

if __name__ == "__main__":
    test_recorder()
