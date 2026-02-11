import sys
import os
import logging
from pathlib import Path

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("Diagnostic")

def check_feature(name, check_func):
    try:
        logger.info(f"Checking {name}...")
        result = check_func()
        if result:
            logger.info(f"PASS: {name}")
            return True
        else:
            logger.error(f"FAIL: {name}")
            return False
    except Exception as e:
        logger.error(f"FAIL: {name} - Exception: {e}")
        return False

def check_recording():
    try:
        import sounddevice
        devices = sounddevice.query_devices()
        logger.info(f"Audio Devices Found: {len(devices)}")
        return len(devices) > 0
    except ImportError:
        logger.error("sounddevice not installed")
        return False

def check_transcription():
    try:
        from src.transcriber import Transcriber
        # Just init, don't run heavy model yet
        logger.info("Initializing Transcriber...")
        # Mock model_size to smallest for quick check or just check import
        import faster_whisper
        return True
    except Exception as e:
        logger.error(f"Transcriber init failed: {e}")
        return False

def check_summarization():
    try:
        from src.summarizer import Summarizer
        import ollama
        s = Summarizer()
        logger.info(f"Summarizer Model (Init): {s.model_name}")
        logger.info(f"Summarizer Default: {s.default_model}")
        
        response = ollama.list()
        available = []
        if hasattr(response, 'models'):
             available = [m.model for m in response.models]
        elif isinstance(response, dict):
             available = [m.get('name', 'unknown') for m in response.get('models', [])]
             
        logger.info(f"Available Models: {available}")
        
        return s.check_model()
    except Exception as e:
        logger.error(f"Summarizer init failed: {e}")
        return False

def check_rag():
    try:
        from src.rag_engine import RagEngine
        r = RagEngine()
        return True
    except Exception as e:
        logger.error(f"RAG init failed: {e}")
        return False

def check_pipeline():
    try:
        from src.pipeline import SequentialPipeline
        p = SequentialPipeline()
        return True
    except Exception as e:
        logger.error(f"Pipeline init failed: {e}")
        return False

if __name__ == "__main__":
    logger.info("Starting System Diagnosis...")
    results = {
        "Recording": check_feature("Recording", check_recording),
        "Transcription": check_feature("Transcription", check_transcription),
        "Summarization": check_feature("Summarization", check_summarization),
        "RAG (Search)": check_feature("RAG", check_rag),
        "Pipeline": check_feature("Pipeline", check_pipeline),
    }
    
    logger.info("-" * 30)
    logger.info("Diagnosis Results:")
    for k, v in results.items():
        logger.info(f"{k}: {'PASS' if v else 'FAIL'}")
    logger.info("-" * 30)
