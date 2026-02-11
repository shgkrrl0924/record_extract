import sys
import os
import logging
from pathlib import Path
from PyQt6.QtWidgets import QApplication

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from src.gui.main_window import MainWindow

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TestGUI")

def test_gui():
    logger.info("Starting GUI Test...")
    app = QApplication(sys.argv)
    
    window = MainWindow()
    window.show()
    
    logger.info("GUI Launched. Please verify:")
    logger.info("1. Dashboard tab is active.")
    logger.info("2. 'Start New Meeting' button works (switches tab).")
    logger.info("3. Recording tab shows Waveform and Timer.")
    logger.info("4. History tab shows Editor and Summary views.")
    
    sys.exit(app.exec())

if __name__ == "__main__":
    test_gui()
