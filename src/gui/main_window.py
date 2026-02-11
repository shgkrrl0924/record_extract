import faster_whisper # MUST IMPORT FIRST to avoid DLL conflict with PyQt6
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QLabel, QStackedWidget, QMessageBox, QProgressDialog, QButtonGroup)
from PyQt6.QtCore import Qt, QFile, QTextStream
from PyQt6.QtGui import QIcon
import logging
import sys
from pathlib import Path

from src.audio_recorder import AudioRecorder
from src.gui.record_widget import RecordWidget
from src.gui.editor_widget import EditorWidget
from src.gui.search_widget import SearchWidget
from src.gui.enrollment_widget import EnrollmentWidget
from src.gui.processing_thread import ProcessingThread

logger = logging.getLogger(__name__)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Local Meeting AI (Pro)")
        self.resize(1280, 850)
        self.center_window()
        
        # Load Stylesheet
        self.load_stylesheet()
        
        # Core Modules
        self.recorder = AudioRecorder()
        self.processing_thread = None
        
        self.init_ui()

    def center_window(self):
        qr = self.frameGeometry()
        cp = self.screen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

    def load_stylesheet(self):
        style_path = Path(__file__).parent / "styles.qss"
        if style_path.exists():
            with open(style_path, "r", encoding="utf-8") as f:
                 self.setStyleSheet(f.read())

    def init_ui(self):
        # Main Layout: HBox (Sidebar | Content)
        main_widget = QWidget()
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.setCentralWidget(main_widget)

        # 1. Sidebar
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(250)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(10, 20, 10, 20)
        sidebar_layout.setSpacing(10)

        # App Title in Sidebar
        title_label = QLabel("Meeting AI")
        title_label.setStyleSheet("font-size: 22px; font-weight: bold; color: white; margin-bottom: 20px;")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sidebar_layout.addWidget(title_label)

        # Navigation Buttons
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        
        self.btn_dashboard = self.create_nav_btn("🏠 대시보드", 0)
        self.btn_record = self.create_nav_btn("🎙️ 녹음 / 실시간", 1)
        self.btn_editor = self.create_nav_btn("📝 기록 / 검토", 2)
        self.btn_search = self.create_nav_btn("🔍 검색", 3)
        self.btn_enroll = self.create_nav_btn("👤 화자 등록", 4)
        
        sidebar_layout.addWidget(self.btn_dashboard)
        sidebar_layout.addWidget(self.btn_record)
        sidebar_layout.addWidget(self.btn_editor)
        sidebar_layout.addWidget(self.btn_search)
        sidebar_layout.addWidget(self.btn_enroll)
        
        sidebar_layout.addStretch()
        
        # Settings at bottom
        btn_settings = QPushButton("⚙️ 설정")
        btn_settings.setObjectName("sidebar_btn")
        btn_settings.clicked.connect(self.open_settings)
        sidebar_layout.addWidget(btn_settings)

        main_layout.addWidget(self.sidebar)

        # 2. Content Area (Stacked Widget)
        self.content_area = QWidget()
        self.content_area.setObjectName("content_area")
        content_layout = QVBoxLayout(self.content_area)
        content_layout.setContentsMargins(20, 20, 20, 20)
        
        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack)
        
        main_layout.addWidget(self.content_area)

        # Initialize Pages
        self.init_pages()
        
        # Select first page
        self.btn_dashboard.setChecked(True)
        self.stack.setCurrentIndex(0)

    def create_nav_btn(self, text, index):
        btn = QPushButton(text)
        btn.setCheckable(True)
        btn.setObjectName("sidebar_btn")
        self.nav_group.addButton(btn, index)
        btn.clicked.connect(lambda: self.stack.setCurrentIndex(index))
        return btn

    def init_pages(self):
        # 0. Dashboard
        self.dashboard_page = QWidget()
        self.init_dashboard_ui()
        self.stack.addWidget(self.dashboard_page)
        
        # 1. Record
        self.record_widget = RecordWidget(self.recorder)
        self.record_widget.recording_finished.connect(self.on_recording_finished)
        self.stack.addWidget(self.record_widget)
        
        # 2. Editor
        self.editor_widget = EditorWidget()
        self.stack.addWidget(self.editor_widget)
        
        # 3. Search
        self.search_widget = SearchWidget()
        self.stack.addWidget(self.search_widget)
        
        # 4. Enrollment
        self.enrollment_widget = EnrollmentWidget()
        self.stack.addWidget(self.enrollment_widget)

    def init_dashboard_ui(self):
        layout = QVBoxLayout(self.dashboard_page)
        
        welcome = QLabel("환영합니다!")
        welcome.setStyleSheet("font-size: 32px; font-weight: bold; color: white;")
        layout.addWidget(welcome)
        
        desc = QLabel("왼쪽 메뉴에서 원하는 기능을 선택하세요.")
        desc.setStyleSheet("font-size: 16px; color: #888;")
        layout.addWidget(desc)
        
        # Quick Actions
        layout.addSpacing(40)
        quick_layout = QHBoxLayout()
        
        btn_quick_rec = QPushButton("🎙️ 새 회의 바로 시작")
        btn_quick_rec.setFixedSize(200, 100)
        btn_quick_rec.setStyleSheet("background-color: #007bff; font-size: 18px; border-radius: 15px;")
        btn_quick_rec.clicked.connect(self.start_new_meeting)
        
        quick_layout.addWidget(btn_quick_rec)
        quick_layout.addStretch()
        layout.addLayout(quick_layout)
        
        layout.addStretch()

    def start_new_meeting(self):
        self.btn_record.setChecked(True)
        self.stack.setCurrentIndex(1)
        # self.record_widget.start_recording() # Optional auto-start

    def open_settings(self):
        from src.gui.settings_dialog import SettingsDialog
        dialog = SettingsDialog(self)
        dialog.exec()

    def on_recording_finished(self, filename, num_speakers):
        logger.info(f"Processing recording: {filename}")
        
        self.progress = QProgressDialog("회의 처리 중 (화자분리 -> 음성인식 -> 요약)...", "취소", 0, 0, self)
        self.progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress.setMinimumDuration(0)
        self.progress.show()

        self.processing_thread = ProcessingThread(filename, num_speakers)
        self.processing_thread.finished_signal.connect(self.on_processing_complete)
        self.processing_thread.error_signal.connect(self.on_processing_error)
        self.processing_thread.start()

    def on_processing_complete(self, transcript, summary, schedule_path=None):
        self.progress.cancel()
        
        # Pass audio path to editor for playback
        # Thread only returns data, but we know the filename from on_recording_finished...
        # Wait, I need to pass the audio filename to the editor too.
        # But here I only get transcript/summary.
        # I should store current_filename in the class.
        
        # Actually processing_thread.audio_path holds it.
        audio_path = self.processing_thread.audio_path
        
        self.editor_widget.load_data(transcript, summary, audio_path)
        
        self.btn_editor.setChecked(True)
        self.stack.setCurrentIndex(2)
        
        QMessageBox.information(self, "완료", "회의 처리가 완료되었습니다!")

    def on_processing_error(self, error_msg):
        self.progress.cancel()
        QMessageBox.critical(self, "오류", f"처리 실패: {error_msg}")
