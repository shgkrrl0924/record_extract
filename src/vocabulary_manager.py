import os
from src.utils import DATA_DIR

VOCAB_FILE = DATA_DIR / "vocabulary.txt"

class VocabularyManager:
    def __init__(self):
        self.terms = self.load_terms()

    def load_terms(self):
        if not VOCAB_FILE.exists():
            return []
        with open(VOCAB_FILE, "r", encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip()]

    def save_terms(self, terms):
        self.terms = terms
        with open(VOCAB_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(terms))

    def get_prompt_text(self):
        if not self.terms:
            return ""
        return ", ".join(self.terms)
