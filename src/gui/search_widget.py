from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, 
                             QLineEdit, QPushButton, QLabel, QListWidget, 
                             QListWidgetItem, QAbstractItemView)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QBrush
import logging
from src.rag_engine import RagEngine

logger = logging.getLogger(__name__)

class SearchWorker(QThread):
    finished = pyqtSignal(list)
    
    def __init__(self, query):
        super().__init__()
        self.query = query
        
    def run(self):
        try:
            rag = RagEngine()
            results = rag.search(self.query, n_results=10)
            self.finished.emit(results)
        except Exception as e:
            logger.error(f"Search failed: {e}")
            self.finished.emit([])

class SearchWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.worker = None

    def init_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        # Header
        title = QLabel("🔍 의미 기반 검색")
        title.setStyleSheet("font-size: 18px; font-weight: bold; margin-bottom: 10px;")
        layout.addWidget(title)

        # Search Bar
        search_layout = QHBoxLayout()
        self.input_query = QLineEdit()
        self.input_query.setPlaceholderText("회의 내용에 대해 질문하세요... (예: '예산에 대해 무슨 말이 있었지?')")
        self.input_query.returnPressed.connect(self.perform_search)
        search_layout.addWidget(self.input_query)

        self.btn_search = QPushButton("검색")
        self.btn_search.clicked.connect(self.perform_search)
        self.btn_search.setStyleSheet("background-color: #007bff; color: white; font-weight: bold;")
        search_layout.addWidget(self.btn_search)
        layout.addLayout(search_layout)

        # Results List
        self.list_results = QListWidget()
        self.list_results.setWordWrap(True)
        self.list_results.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        layout.addWidget(self.list_results)

    def perform_search(self):
        query = self.input_query.text().strip()
        if not query:
            return

        self.btn_search.setEnabled(False)
        self.list_results.clear()
        self.list_results.addItem("검색 중...")
        
        # Run in thread to avoid UI freeze if loading model takes time
        self.worker = SearchWorker(query)
        self.worker.finished.connect(self.display_results)
        self.worker.start()

    def display_results(self, results):
        self.list_results.clear()
        self.btn_search.setEnabled(True)

        if not results:
            self.list_results.addItem("결과를 찾을 수 없습니다.")
            return

        for r in results:
            text = r['text']
            meta = r['metadata']
            score = r['distance']
            
            # Formatting
            date = meta.get('date', 'Unknown Date')
            title = meta.get('title', 'Unknown Meeting')
            
            item_text = f"[{date} - {title}] (유사도: {score:.2f})\n{text}"
            
            item = QListWidgetItem(item_text)
            # visual separation
            item.setBackground(QBrush(QColor(40, 40, 40))) 
            item.setForeground(QBrush(QColor(220, 220, 220)))
            
            self.list_results.addItem(item)
            
            # Spacer
            self.list_results.addItem(QListWidgetItem("")) 
