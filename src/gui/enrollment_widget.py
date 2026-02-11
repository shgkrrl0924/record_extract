from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, 
                             QLineEdit, QPushButton, QLabel, QListWidget, 
                             QMessageBox, QProgressBar)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
import logging
import os
from src.audio_recorder import AudioRecorder
from src.voiceprint_manager import VoiceprintManager
from src.utils import DATA_DIR, RECORDINGS_DIR

logger = logging.getLogger(__name__)

class EnrollmentWorker(QThread):
    finished = pyqtSignal(bool, str) # success, message
    
    def __init__(self, name, audio_path):
        super().__init__()
        self.name = name
        self.audio_path = audio_path
        
    def run(self):
        try:
            manager = VoiceprintManager()
            success = manager.enroll_speaker(self.name, self.audio_path)
            if success:
                self.finished.emit(True, f"Successfully enrolled {self.name}")
            else:
                self.finished.emit(False, "Failed to generate embedding.")
        except Exception as e:
            self.finished.emit(False, str(e))

class EnrollmentWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.recorder = AudioRecorder()
        self.recording_path = None
        self.worker = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        title = QLabel("🎙️ 화자 등록")
        title.setStyleSheet("font-size: 18px; font-weight: bold; margin-bottom: 10px;")
        layout.addWidget(title)
        
        layout.addWidget(QLabel("1. 이름 입력:"))
        self.input_name = QLineEdit()
        self.input_name.setPlaceholderText("예: 김철수")
        layout.addWidget(self.input_name)
        
        layout.addWidget(QLabel("2. 목소리 녹음 (최소 10초):"))
        self.btn_record = QPushButton("녹음 시작 (클릭하여 시작/중지)")
        self.btn_record.clicked.connect(self.toggle_recording)
        self.btn_record.setStyleSheet("background-color: #4CAF50; color: white;")
        layout.addWidget(self.btn_record)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.btn_enroll = QPushButton("화자 등록")
        self.btn_enroll.clicked.connect(self.enroll)
        self.btn_enroll.setEnabled(False)
        layout.addWidget(self.btn_enroll)
        
        layout.addWidget(QLabel("등록된 화자 목록:"))
        self.list_speakers = QListWidget()
        self.refresh_list()
        layout.addWidget(self.list_speakers)
        
        # Timer for recording progress
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_progress)
        self.recording_seconds = 0

    def toggle_recording(self):
        if not self.recorder.is_recording:
            # Start
            self.recorder.start_recording() # Uses default device
            self.btn_record.setText("녹음 중지")
            self.btn_record.setStyleSheet("background-color: #f44336; color: white;")
            self.recording_seconds = 0
            self.progress_bar.setValue(0)
            self.timer.start(100)
            self.btn_enroll.setEnabled(False)
        else:
            # Stop
            self.recording_path = self.recorder.stop_recording()
            self.timer.stop()
            self.btn_record.setText("녹음 시작")
            self.btn_record.setStyleSheet("background-color: #4CAF50; color: white;")
            self.btn_enroll.setEnabled(True)
            logger.info(f"Recorded for enrollment: {self.recording_path}")

    def update_progress(self):
        if self.recorder.is_recording:
            self.recording_seconds += 0.1
            # Visual feedback
            self.progress_bar.setValue(min(100, int(self.recording_seconds * 10 / 3))) # Max 30s bar?
            self.progress_bar.setFormat(f"녹음 중: {self.recording_seconds:.1f}초")

    def enroll(self):
        name = self.input_name.text().strip()
        if not name:
            QMessageBox.warning(self, "오류", "이름을 입력해주세요.")
            return
        if not self.recording_path:
            QMessageBox.warning(self, "오류", "먼저 목소리를 녹음해주세요.")
            return

        self.btn_enroll.setEnabled(False)
        self.progress_bar.setFormat("처리 중...")
        
        self.worker = EnrollmentWorker(name, self.recording_path)
        self.worker.finished.connect(self.on_enrollment_finished)
        self.worker.start()

    def on_enrollment_finished(self, success, message):
        self.btn_enroll.setEnabled(True)
        self.progress_bar.setFormat("대기")
        self.progress_bar.setValue(0)
        
        if success:
            QMessageBox.information(self, "성공", "등록되었습니다!")
            self.refresh_list()
            self.input_name.clear()
        else:
            QMessageBox.warning(self, "오류", message)

    def refresh_list(self):
        self.list_speakers.clear()
        vp_dir = DATA_DIR / "voiceprints"
        if vp_dir.exists():
            for f in vp_dir.glob("*.npy"):
                self.list_speakers.addItem(f.stem)
