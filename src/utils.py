import os
import logging
from pathlib import Path

# Project Root
ROOT_DIR = Path(__file__).parent.parent
DATA_DIR = ROOT_DIR / "data"
RECORDINGS_DIR = DATA_DIR / "recordings"
MODELS_DIR = DATA_DIR / "models"
DB_PATH = DATA_DIR / "meeting_db.sqlite"

# Ensure directories exist
for d in [DATA_DIR, RECORDINGS_DIR, MODELS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

def setup_logging(name="LocalMeetingAI"):
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(DATA_DIR / "app.log", encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(name)
