import sys
import torch
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("EnvCheck")

def check_env():
    logger.info(f"Python Version: {sys.version}")
    
    # Check CUDA
    cuda_available = torch.cuda.is_available()
    logger.info(f"CUDA Available: {cuda_available}")
    if cuda_available:
        logger.info(f"CUDA Device: {torch.cuda.get_device_name(0)}")
        logger.info(f"CUDA Version: {torch.version.cuda}")
    else:
        logger.warning("CUDA is NOT available. Models will run on CPU (SLOW).")

    # Check Libraries
    try:
        import PyQt6
        logger.info(f"PyQt6: Installed ({PyQt6.__version__ if hasattr(PyQt6, '__version__') else 'Unknown'})")
    except ImportError:
        logger.error("PyQt6: NOT INSTALLED")

    try:
        import sounddevice
        logger.info(f"SoundDevice: Installed ({sounddevice.__version__})")
        logger.info(f"Audio Devices: {len(sounddevice.query_devices())} found")
    except ImportError:
        logger.error("SoundDevice: NOT INSTALLED")

    try:
        import faster_whisper
        logger.info("Faster-Whisper: Installed")
    except ImportError:
        logger.error("Faster-Whisper: NOT INSTALLED")

    try:
        import pyannote.audio
        logger.info("Pyannote.audio: Installed")
    except ImportError:
        logger.error("Pyannote.audio: NOT INSTALLED")

if __name__ == "__main__":
    check_env()
