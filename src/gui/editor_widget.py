from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, 
                             QTextEdit, QLabel, QLineEdit, QPushButton, 
                             QSplitter, QComboBox, QGroupBox, QFrame)
from PyQt6.QtCore import Qt
import logging
from src.gui.audio_player import AudioPlayer

logger = logging.getLogger(__name__)

class EditorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        # 1. Top Bar: Title & Actions
        top_layout = QHBoxLayout()
        
        lbl_title = QLabel("📝 회의 기록 및 요약")
        lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: white;")
        top_layout.addWidget(lbl_title)
        
        top_layout.addStretch()
        
        self.btn_export = QPushButton("💾 내보내기")
        top_layout.addWidget(self.btn_export)
        
        layout.addLayout(top_layout)

        # 2. Main Splitter (Transcript vs Summary)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)
        layout.addWidget(splitter, 1) # Stretch factor 1

        # Left: Transcript
        transcript_container = QWidget()
        transcript_layout = QVBoxLayout(transcript_container)
        transcript_layout.setContentsMargins(0, 0, 0, 0)
        
        transcript_header = QHBoxLayout()
        transcript_header.addWidget(QLabel("상세 기록"))
        transcript_header.addStretch()
        
        # Speaker Mapping In-place
        self.combo_speakers = QComboBox()
        self.combo_speakers.setPlaceholderText("화자 선택")
        self.combo_speakers.setFixedWidth(120)
        self.input_name = QLineEdit()
        self.input_name.setPlaceholderText("새 이름")
        self.input_name.setFixedWidth(100)
        self.btn_rename = QPushButton("변경")
        self.btn_rename.clicked.connect(self.apply_mapping)
        self.btn_rename.setFixedWidth(50)
        
        transcript_header.addWidget(self.combo_speakers)
        transcript_header.addWidget(self.input_name)
        transcript_header.addWidget(self.btn_rename)
        
        transcript_layout.addLayout(transcript_header)
        
        self.text_transcript = QTextEdit()
        self.text_transcript.setReadOnly(True)
        self.text_transcript.setStyleSheet("font-size: 14px; line-height: 1.6;")
        transcript_layout.addWidget(self.text_transcript)
        
        splitter.addWidget(transcript_container)

        # Right: Summary
        summary_container = QWidget()
        summary_layout = QVBoxLayout(summary_container)
        summary_layout.setContentsMargins(0, 0, 0, 0)
        
        summary_layout.addWidget(QLabel("AI 요약"))
        self.text_summary = QTextEdit()
        self.text_summary.setReadOnly(False) # Allow editing summary
        self.text_summary.setStyleSheet("font-size: 14px; line-height: 1.6;")
        summary_layout.addWidget(self.text_summary)
        
        splitter.addWidget(summary_container)
        
        # Set initial sizes (60% Transcript, 40% Summary)
        splitter.setSizes([600, 400])

        # 3. Audio Player Section (Bottom)
        self.audio_player = AudioPlayer()
        layout.addWidget(self.audio_player)

    def load_data(self, transcript_data, summary_text, audio_path=None):
        """
        Loads data into the editor.
        transcript_data: List of dicts [{'speaker': '0', 'text': 'Hello', 'start': 0.0, 'end': 1.0}]
        """
        self.transcript_data = transcript_data # Store for reference
        
        formatted_text = ""
        speakers = set()
        
        # Construct HTML with time anchors if possible
        # For now, just pretty format
        for segment in transcript_data:
            spk = segment.get('speaker', 'Unknown')
            text = segment.get('text', '')
            # time_str = f"[{segment.get('start', 0):.1f}s]" 
            
            speakers.add(spk)
            # formatted_text += f"<p><span style='color: #4dabf7; font-weight: bold;'>{spk}</span> <span style='color: #888; font-size: 12px;'>{time_str}</span><br>{text}</p><br>"
            formatted_text += f"""
            <div style="margin-bottom: 15px;">
                <span style="color: #4dabf7; font-weight: bold;">{spk}</span>: 
                <span style="color: #e0e0e0;">{text}</span>
            </div>
            """
            
        self.text_transcript.setHtml(formatted_text)
        self.text_summary.setText(summary_text)
        
        # Update Speaker Dropdown
        self.combo_speakers.clear()
        self.combo_speakers.addItems(sorted(list(speakers)))
        
        # Load Audio
        if audio_path:
            self.audio_player.load_audio(audio_path)

    def apply_mapping(self):
        target_speaker = self.combo_speakers.currentText()
        new_name = self.input_name.text()
        
        if not new_name or not target_speaker:
            return

        # Update visual only for now (Deep update requires re-processing logic or storing map)
        current_html = self.text_transcript.toHtml()
        
        # Simple string replace might be risky for common words, but efficient for unique tokens like "Speaker 0"
        # Ideally we rebuild from self.transcript_data
        
        # Update Internal Data
        for seg in self.transcript_data:
            if seg.get('speaker') == target_speaker:
                seg['speaker'] = new_name
                
        # Re-render
        # Preserve Summary? Yes
        summary_content = self.text_summary.toPlainText() # User might have edited it
        
        self.load_data(self.transcript_data, summary_content, None) # Don't reload audio
        
        logger.info(f"Renamed {target_speaker} to {new_name}")
        self.input_name.clear()
