import sys
import logging
from PyQt6.QtWidgets import QApplication
from src.utils import setup_logging
from src.gui.main_window import MainWindow

# Config logging
logger = setup_logging()

def main():
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("Local Meeting AI")
        
        logger.info("Application starting...")
        
        main_win = MainWindow()
        main_win.show()
        
        sys.exit(app.exec())
    except Exception as e:
        logger.critical(f"Application crash: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
