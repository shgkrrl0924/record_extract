from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QPushButton, QSlider, QLabel, QVBoxLayout)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtCore import QUrl, Qt, QTime
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class AudioPlayer(QWidget):
    def __init__(self):
        super().__init__()
        self.player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        
        # Connect Signals
        self.player.positionChanged.connect(self.position_changed)
        self.player.durationChanged.connect(self.duration_changed)
        
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        # Seek Bar Area
        seek_layout = QHBoxLayout()
        self.lbl_current = QLabel("00:00")
        self.lbl_total = QLabel("00:00")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.sliderMoved.connect(self.set_position)
        
        seek_layout.addWidget(self.lbl_current)
        seek_layout.addWidget(self.slider)
        seek_layout.addWidget(self.lbl_total)
        layout.addLayout(seek_layout)

        # Controls Area
        controls_layout = QHBoxLayout()
        
        self.btn_play = QPushButton("▶ 재생")
        self.btn_play.setFixedWidth(80)
        self.btn_play.clicked.connect(self.toggle_play)
        
        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(70)
        self.audio_output.setVolume(0.7)
        self.slider_volume.valueChanged.connect(lambda v: self.audio_output.setVolume(v / 100))
        self.slider_volume.setFixedWidth(100)
        
        controls_layout.addWidget(self.btn_play)
        controls_layout.addWidget(QLabel("볼륨"))
        controls_layout.addWidget(self.slider_volume)
        controls_layout.addStretch()
        
        layout.addLayout(controls_layout)

    def load_audio(self, file_path):
        """Loads an audio file."""
        if not file_path:
            return
        
        path = Path(file_path)
        if not path.exists():
            logger.error(f"Audio file not found: {path}")
            return

        url = QUrl.fromLocalFile(str(path))
        self.player.setSource(url)
        self.btn_play.setText("▶ 재생")
        logger.info(f"Loaded audio: {path}")

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.btn_play.setText("▶ 재생")
        else:
            self.player.play()
            self.btn_play.setText("⏸ 일시정지")

    def position_changed(self, position):
        self.slider.setValue(position)
        self.lbl_current.setText(self.format_time(position))

    def duration_changed(self, duration):
        self.slider.setRange(0, duration)
        self.lbl_total.setText(self.format_time(duration))

    def set_position(self, position):
        self.player.setPosition(position)

    def format_time(self, ms):
        seconds = (ms // 1000) % 60
        minutes = (ms // 60000) % 60
        hours = (ms // 3600000)
        
        if hours > 0:
            return f"{hours:02}:{minutes:02}:{seconds:02}"
        return f"{minutes:02}:{seconds:02}"
