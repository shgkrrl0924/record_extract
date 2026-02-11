from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, 
                             QTextEdit, QPushButton, QLabel, QTabWidget,
                             QWidget, QMessageBox)
import logging
from src.vocabulary_manager import VocabularyManager

logger = logging.getLogger(__name__)

class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.resize(600, 400)
        self.vocab_manager = VocabularyManager()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # Tab 1: Vocabulary
        self.vocab_tab = QWidget()
        self.init_vocab_tab()
        self.tabs.addTab(self.vocab_tab, "사용자 지정 단어장")

        # Buttons
        btn_layout = QHBoxLayout()
        self.btn_save = QPushButton("모두 저장")
        self.btn_save.clicked.connect(self.save_all)
        self.btn_save.setStyleSheet("background-color: #007bff; color: white;")
        
        self.btn_cancel = QPushButton("닫기")
        self.btn_cancel.clicked.connect(self.close)
        
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_save)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def init_vocab_tab(self):
        layout = QVBoxLayout()
        self.vocab_tab.setLayout(layout)

        layout.addWidget(QLabel("사용자 지정 단어 입력 (한 줄에 하나씩):"))
        layout.addWidget(QLabel("이 단어들은 음성 인식 시 우선순위가 높아집니다."))

        self.text_vocab = QTextEdit()
        # Load existing terms
        terms = self.vocab_manager.load_terms()
        self.text_vocab.setPlainText("\n".join(terms))
        layout.addWidget(self.text_vocab)

    def save_all(self):
        # Save Vocabulary
        vocab_text = self.text_vocab.toPlainText()
        terms = [t.strip() for t in vocab_text.split("\n") if t.strip()]
        self.vocab_manager.save_terms(terms)
        
        logger.info(f"Saved {len(terms)} custom terms.")
        QMessageBox.information(self, "설정 저장됨", "설정이 성공적으로 업데이트되었습니다.")
        self.accept()
