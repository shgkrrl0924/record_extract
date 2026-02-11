import logging
import sys
import os

# Add project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("VerifyImports")

def check_import(module_name):
    try:
        logger.info(f"Importing {module_name}...")
        __import__(module_name)
        logger.info(f"✅ {module_name} imported successfully.")
        return True
    except ImportError as e:
        logger.error(f"❌ Failed to import {module_name}: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Error during import of {module_name}: {e}")
        return False

def run_checks():
    modules = [
        "src.utils",
        "src.audio_recorder",
        "src.vocabulary_manager",
        "src.schedule_extractor",
        "src.vad_processor",
        "src.voiceprint_manager",
        "src.diarizer",
        "src.transcriber",
        "src.summarizer",
        "src.rag_engine",
        "src.pipeline",
        "src.gui.main_window"
    ]
    
    success = True
    for mod in modules:
        if not check_import(mod):
            success = False
            
    if success:
        logger.info("All modules verified!")
        sys.exit(0)
    else:
        logger.error("Some modules failed.")
        sys.exit(1)

if __name__ == "__main__":
    run_checks()
