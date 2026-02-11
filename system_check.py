
import sys
import os
import torch
import logging
import sounddevice
import ollama

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("SystemCheck")

def check_env():
    logger.info("=== 1. Environment Check ===")
    logger.info(f"Python: {sys.version.split()[0]}")
    
    # Check CUDA
    cuda_available = torch.cuda.is_available()
    logger.info(f"CUDA Available: {cuda_available}")
    if cuda_available:
        try:
            logger.info(f"CUDA Device: {torch.cuda.get_device_name(0)}")
            logger.info(f"CUDA Version: {torch.version.cuda}")
        except Exception as e:
            logger.warning(f"Could not get CUDA details: {e}")
    else:
        logger.warning("CUDA is NOT available. Models will run on CPU (SLOW).")

    # Check Libraries
    libs = ["PyQt6", "sounddevice", "faster_whisper", "pyannote.audio", "ollama", "ics"]
    for lib in libs:
        try:
            __import__(lib)
            logger.info(f"Library '{lib}': INSTALLED")
        except ImportError:
            logger.error(f"Library '{lib}': NOT INSTALLED")

def check_ollama():
    logger.info("=== 2. Ollama & Models Check ===")
    try:
        response = ollama.list()
        available_models = []
        if hasattr(response, 'models'):
             available_models = [m.model for m in response.models]
        elif isinstance(response, dict):
             available_models = [m.get('name') or m.get('model') for m in response.get('models', [])]
        
        logger.info(f"Available Models: {available_models}")
        
        required_model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        if any(m.startswith(required_model) for m in available_models):
            logger.info(f"Required Model '{required_model}': FOUND")
        else:
            logger.warning(f"Required Model '{required_model}': NOT FOUND (Run 'ollama pull {required_model}')")
            
    except Exception as e:
        logger.error(f"Ollama Check Failed: {e}")

def check_components():
    logger.info("=== 3. Component Initialization Check ===")
    
    # Recording
    try:
        devices = sounddevice.query_devices()
        logger.info(f"Recording: PASS ({len(devices)} devices found)")
    except Exception as e:
        logger.error(f"Recording: FAIL ({e})")
        
    # Transcription
    try:
        from src.transcriber import Transcriber
        logger.info("Transcription (Import): PASS")
    except Exception as e:
        logger.error(f"Transcription (Import): FAIL ({e})")

    # Summarization
    try:
        from src.summarizer import Summarizer
        s = Summarizer()
        logger.info(f"Summarizer Config: PASS (Model: {s.model_name})")
    except Exception as e:
        logger.error(f"Summarizer Config: FAIL ({e})")

    # Schedule Extractor (Target Fix Check)
    try:
        from src.schedule_extractor import ScheduleExtractor
        ex = ScheduleExtractor()
        target = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        if ex.model_name == target:
            logger.info(f"ScheduleExtractor Fix: PASS (Model: {ex.model_name})")
        else:
            logger.error(f"ScheduleExtractor Fix: FAIL (Expected {target}, got {ex.model_name})")
    except Exception as e:
        logger.error(f"ScheduleExtractor Init: FAIL ({e})")

    # RAG
    try:
        from src.rag_engine import RagEngine
        # Creating instance might load vectors, keep it light if possible or just try import
        # r = RagEngine() 
        logger.info("RAG Engine (Import): PASS")
    except Exception as e:
        logger.error(f"RAG Engine (Import): FAIL ({e})")

    # Pipeline
    try:
        from src.pipeline import SequentialPipeline
        p = SequentialPipeline()
        logger.info("Pipeline Structure: PASS")
    except Exception as e:
        logger.error(f"Pipeline Structure: FAIL ({e})")

if __name__ == "__main__":
    print("\n--- Starting Integrated System Diagnosis ---\n")
    check_env()
    print()
    check_ollama()
    print()
    check_components()
    print("\n--- Diagnosis Complete ---\n")
