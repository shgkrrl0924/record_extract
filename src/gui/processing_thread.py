from PyQt6.QtCore import QThread, pyqtSignal
import logging
from src.pipeline import SequentialPipeline

logger = logging.getLogger(__name__)

class ProcessingThread(QThread):
    # Updated signal to include schedule_path (str or None)
    finished_signal = pyqtSignal(list, str, object) # transcript, summary, schedule_path
    error_signal = pyqtSignal(str)

    def __init__(self, audio_path, num_speakers=None):
        super().__init__()
        self.audio_path = audio_path
        self.num_speakers = num_speakers
        self.pipeline = SequentialPipeline()

    def run(self):
        try:
            logger.info(f"Processing Thread Started for {self.audio_path}")
            # Unpack 3 values
            transcript, summary, schedule_path = self.pipeline.run(self.audio_path, self.num_speakers)
            self.finished_signal.emit(transcript, summary, schedule_path)
        except Exception as e:
            logger.error(f"Processing failed: {e}", exc_info=True)
            self.error_signal.emit(str(e))
