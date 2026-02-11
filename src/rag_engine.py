import logging
import json
import numpy as np
import os
from pathlib import Path
from sentence_transformers import SentenceTransformer
from src.utils import DATA_DIR

logger = logging.getLogger(__name__)

class RagEngine:
    def __init__(self, persistence_path=None):
        self.db_path = persistence_path or (DATA_DIR / "rag_db")
        self.db_path.mkdir(parents=True, exist_ok=True)
        
        self.json_path = self.db_path / "rag_index.json"
        self.npy_path = self.db_path / "rag_embeddings.npy"
        
        self.documents = []   # List of dicts {id, text, metadata}
        self.embeddings = None # Numpy array (N, D)
        
        self.model_name = "all-MiniLM-L6-v2"
        self.embedder = None
        
        self.load_index()

    def load_model(self):
        """Loads the embedding model (lazy loading)."""
        if self.embedder is None:
            logger.info(f"Loading embedding model: {self.model_name}")
            # CPU is usually fine for this small model
            self.embedder = SentenceTransformer(self.model_name, device="cpu")

    def load_index(self):
        """Loads data from disk."""
        if self.json_path.exists():
            with open(self.json_path, 'r', encoding='utf-8') as f:
                self.documents = json.load(f)
        else:
            self.documents = []

        if self.npy_path.exists():
            self.embeddings = np.load(self.npy_path)
        else:
            self.embeddings = None
        
        logger.info(f"Loaded RAG index with {len(self.documents)} documents.")

    def save_index(self):
        """Saves data to disk."""
        with open(self.json_path, 'w', encoding='utf-8') as f:
            json.dump(self.documents, f, ensure_ascii=False, indent=2)
        
        if self.embeddings is not None:
            np.save(self.npy_path, self.embeddings)
        
        logger.info("Saved RAG index.")

    def chunk_text(self, text, chunk_size=3):
        sentences = text.split(". ")
        chunks = []
        for i in range(0, len(sentences), chunk_size):
            chunk = ". ".join(sentences[i:i+chunk_size])
            if chunk.strip():
                chunks.append(chunk)
        return chunks

    def index_meeting(self, meeting_id, transcript_text, metadata=None):
        self.load_model()
        logger.info(f"Indexing meeting: {meeting_id}")
        
        chunks = self.chunk_text(transcript_text)
        if not chunks:
            return

        new_docs = []
        new_embeddings = self.embedder.encode(chunks) # Returns (M, D) numpy array

        base_metadata = metadata or {"source": meeting_id}
        
        for i, chunk in enumerate(chunks):
            doc = {
                "id": f"{meeting_id}_{i}",
                "text": chunk,
                "metadata": base_metadata.copy()
            }
            doc["metadata"]["chunk_index"] = i
            doc["metadata"]["meeting_id"] = meeting_id
            new_docs.append(doc)

        # Update Memory
        self.documents.extend(new_docs)
        if self.embeddings is None:
            self.embeddings = new_embeddings
        else:
            self.embeddings = np.vstack([self.embeddings, new_embeddings])
            
        # Save to Disk
        self.save_index()
        logger.info(f"Indexed {len(chunks)} chunks.")

    def search(self, query_text, n_results=5):
        if self.embeddings is None or len(self.documents) == 0:
            return []

        self.load_model()
        query_vec = self.embedder.encode([query_text])[0] # (D,)
        
        # Cosine Similarity (assuming normalized? usually not by default, but dot product is good enough for ranking)
        # SBERT outputs are normalized usually.
        scores = np.dot(self.embeddings, query_vec) # (N,)
        
        # Get top K indices
        top_k_indices = np.argsort(scores)[::-1][:n_results]
        
        results = []
        for idx in top_k_indices:
            doc = self.documents[idx]
            score = float(scores[idx])
            results.append({
                "text": doc['text'],
                "metadata": doc['metadata'],
                "distance": score # Higher is better for dot product
            })
            
        return results
