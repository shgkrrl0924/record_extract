from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QLabel, QComboBox, QSpinBox, QTextEdit)
from PyQt6.QtCore import QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QColor
import logging
import numpy as np
from datetime import datetime
from src.gui.live_transcriber import LiveTranscriber

logger = logging.getLogger(__name__)

class WaveformWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(100)
        self.setMaximumHeight(150)
        self.data = np.zeros(1024)
        # Transparent background for better integration
        self.setStyleSheet("background-color: transparent;")

    def update_data(self, data):
        # Downsample if too large
        if len(data) > 1024:
            step = len(data) // 1024
            self.data = data[::step]
        else:
            self.data = data
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        width = self.width()
        height = self.height()
        mid_y = height / 2

        # Draw Background (Darker)
        painter.fillRect(0, 0, width, height, QColor(30, 30, 30))

        # Draw Center Line
        painter.setPen(QColor(60, 60, 60))
        painter.drawLine(0, int(mid_y), width, int(mid_y))

        # Draw Waveform
        painter.setPen(QColor(0, 123, 255)) # Blue
        if self.data is not None and len(self.data) > 1:
            step_x = width / len(self.data)
            
            # Simple line drawing
            prev_x = 0
            prev_y = mid_y
            
            for i in range(len(self.data)):
                x = i * step_x
                val = self.data[i]
                # Amplify
                y = mid_y - (val * mid_y * 1.5) 
                
                painter.drawLine(int(prev_x), int(prev_y), int(x), int(y))
                prev_x = x
                prev_y = y

class RecordWidget(QWidget):
    recording_finished = pyqtSignal(str, int) # filename, num_speakers

    def __init__(self, recorder):
        super().__init__()
        self.recorder = recorder
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_ui)
        self.recording_start_time = None
        self.live_transcriber = None
        
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        # 1. Header (Status & Timer)
        header_layout = QHBoxLayout()
        
        self.lbl_status = QLabel("Ready")
        self.lbl_status.setStyleSheet("font-size: 18px; color: #888;")
        
        self.lbl_timer = QLabel("00:00:00")
        self.lbl_timer.setStyleSheet("font-size: 24px; font-weight: bold; color: white;")
        
        header_layout.addWidget(self.lbl_status)
        header_layout.addStretch()
        header_layout.addWidget(self.lbl_timer)
        
        layout.addLayout(header_layout)

        # 2. Waveform
        self.waveform = WaveformWidget()
        layout.addWidget(self.waveform)

        # 3. Live Transcript Area
        layout.addWidget(QLabel("실시간 자막 (Live Quote)"))
        self.text_live = QTextEdit()
        self.text_live.setReadOnly(True)
        self.text_live.setPlaceholderText("녹음을 시작하면 여기에 실시간으로 대화 내용이 표시됩니다...")
        self.text_live.setStyleSheet("font-size: 16px; color: #ddd; background-color: #252525; border: none;")
        layout.addWidget(self.text_live)

        # 4. Controls
        controls_layout = QHBoxLayout()
        
        self.combo_devices = QComboBox()
        self.combo_devices.setMinimumWidth(200)
        self.refresh_devices()
        controls_layout.addWidget(QLabel("마이크:"))
        controls_layout.addWidget(self.combo_devices)

        controls_layout.addWidget(QLabel("참여자 수:"))
        self.spin_speakers = QSpinBox()
        self.spin_speakers.setRange(1, 10)
        self.spin_speakers.setValue(2) # Default
        controls_layout.addWidget(self.spin_speakers)
        
        controls_layout.addStretch()

        self.btn_record = QPushButton("● 녹음 시작")
        self.btn_record.setFixedWidth(150)
        self.btn_record.setFixedHeight(50)
        self.btn_record.setStyleSheet("""
            QPushButton { background-color: #dc3545; color: white; font-weight: bold; font-size: 16px; border-radius: 25px; }
            QPushButton:hover { background-color: #c82333; }
        """)
        self.btn_record.clicked.connect(self.toggle_recording)
        controls_layout.addWidget(self.btn_record)

        layout.addLayout(controls_layout)

    def refresh_devices(self):
        self.combo_devices.clear()
        try:
            devices = self.recorder.list_devices()
            for i, d in enumerate(devices):
                # Only adding inputs
                self.combo_devices.addItem(f"{d['name']}", userData=d.get('index', i))
        except Exception as e:
            logger.error(f"Device list error: {e}")
            self.combo_devices.addItem("Default Device", userData=None)

    def toggle_recording(self):
        if not self.recorder.is_recording:
            # Start
            device_index = self.combo_devices.currentData()
            self.recorder.start_recording(device_index)
            
            self.recording_start_time = datetime.now()
            self.timer.start(50) 
            
            self.btn_record.setText("■ 녹음 종료")
            self.lbl_status.setText("🔴 Recording...")
            self.lbl_status.setStyleSheet("font-size: 18px; color: #ff5555; font-weight: bold;")
            
            self.combo_devices.setEnabled(False)
            self.spin_speakers.setEnabled(False)
            self.text_live.clear()
            
            # Start Live Transcriber
            # Create a queue for live transcription and attach to recorder
            import queue
            live_queue = queue.Queue()
            self.recorder.live_queue = live_queue
            
            self.live_transcriber = LiveTranscriber(live_queue)
            self.live_transcriber.partial_transcript.connect(self.append_live_text)
            self.live_transcriber.start()
                
        else:
            # Stop
            filename = self.recorder.stop_recording()
            self.timer.stop()
            
            # Stop Live Transcriber
            if self.live_transcriber:
                self.live_transcriber.stop()
                self.live_transcriber = None
            
            self.btn_record.setText("● 녹음 시작")
            self.lbl_status.setText("Ready")
            self.lbl_status.setStyleSheet("font-size: 18px; color: #888;")
            
            self.combo_devices.setEnabled(True)
            self.spin_speakers.setEnabled(True)
            
            # Reset Waveform
            self.waveform.update_data(np.zeros(1024))
            
            if filename:
                num_speakers = self.spin_speakers.value()
                logger.info(f"Recording finished: {filename}")
                self.recording_finished.emit(filename, num_speakers)

    def update_ui(self):
        if self.recorder.is_recording:
            # Update Timer
            if self.recording_start_time:
                duration = datetime.now() - self.recording_start_time
                total_seconds = int(duration.total_seconds())
                hours, remainder = divmod(total_seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                self.lbl_timer.setText(f"{hours:02}:{minutes:02}:{seconds:02}")

            # Update Waveform
            data = self.recorder.get_current_waveform()
            self.waveform.update_data(data)

    def append_live_text(self, text):
        self.text_live.moveCursor(self.text_live.textCursor().MoveOperation.End)
        self.text_live.insertPlainText(text + " ")
        self.text_live.ensureCursorVisible()
