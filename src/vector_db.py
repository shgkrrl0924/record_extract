import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)


class VectorDB:
    """
    Primary backend: ChromaDB.
    Fallback backend: local JSON/NumPy index with SBERT or lexical scoring.
    The public return shape of search() remains Chroma-compatible.
    """

    def __init__(self, db_path: Path, backend_preference: Optional[str] = None):
        self.db_path = Path(db_path)
        self.db_path.mkdir(parents=True, exist_ok=True)

        self.client = None
        self.collection = None
        self.backend = "none"

        self.embedder = None
        self.documents: List[Dict] = []
        self.embeddings: Optional[np.ndarray] = None
        self.json_path = self.db_path / "fallback_index.json"
        self.npy_path = self.db_path / "fallback_embeddings.npy"
        self.backend_preference = (
            (backend_preference or os.getenv("VECTOR_DB_BACKEND", "auto")).strip().lower()
        )

        if self.backend_preference in ("fallback", "local"):
            logger.info("VECTOR_DB_BACKEND is set to fallback; skipping Chroma initialization.")
            self.client = None
            self.collection = None
            self.backend = "fallback"
            self._load_fallback()
            self._ensure_embedder()
            return

        try:
            import chromadb
            from chromadb.utils import embedding_functions

            self.client = chromadb.PersistentClient(path=str(self.db_path))
            self.embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name="all-MiniLM-L6-v2"
            )
            self.collection = self.client.get_or_create_collection(
                name="meeting_segments",
                embedding_function=self.embedding_fn,
            )
            self.backend = "chroma"
            logger.info(f"VectorDB initialized with Chroma at {self.db_path}")
        except Exception as e:
            logger.error(f"Chroma initialization failed. Falling back to local index: {e}")
            self.client = None
            self.collection = None
            self.backend = "fallback"
            self._load_fallback()
            self._ensure_embedder()

    def _ensure_embedder(self):
        if self.embedder is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer

            self.embedder = SentenceTransformer(
                "all-MiniLM-L6-v2",
                device="cpu",
                local_files_only=True,
            )
            logger.info("Fallback vector embedder loaded.")
        except Exception as e:
            self.embedder = None
            logger.warning(f"Fallback embedder unavailable. Using lexical search only: {e}")

    def has_indexed_data(self) -> bool:
        if self.backend == "chroma" and self.collection:
            try:
                return self.collection.count() > 0
            except Exception:
                return False
        return len(self.documents) > 0

    def _load_fallback(self):
        if self.json_path.exists():
            with open(self.json_path, "r", encoding="utf-8") as f:
                self.documents = json.load(f)
        else:
            self.documents = []

        if self.npy_path.exists():
            self.embeddings = np.load(self.npy_path)
        else:
            self.embeddings = None

    def _save_fallback(self):
        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump(self.documents, f, ensure_ascii=False, indent=2)
        if self.embeddings is None:
            if self.npy_path.exists():
                try:
                    self.npy_path.unlink()
                except OSError:
                    # Windows can temporarily lock the file; keep stale file as fallback.
                    logger.warning(f"Could not remove stale embedding file: {self.npy_path}")
        else:
            np.save(self.npy_path, self.embeddings)

    def _rebuild_embeddings(self):
        if not self.documents:
            self.embeddings = None
            return
        self._ensure_embedder()
        if self.embedder is None:
            self.embeddings = None
            return
        texts = [d["text"] for d in self.documents]
        self.embeddings = self.embedder.encode(texts)

    def _to_chroma_shape(
        self,
        ids: List[str],
        metadatas: List[Dict],
        documents: List[str],
        distances: List[float],
    ):
        return {
            "ids": [ids],
            "metadatas": [metadatas],
            "documents": [documents],
            "distances": [distances],
        }

    def add_segments(self, meeting_id, segments):
        if not segments:
            return

        if self.backend == "chroma" and self.collection:
            ids = []
            documents = []
            metadatas = []
            for i, seg in enumerate(segments):
                text = (seg.get("text") or "").strip()
                if not text:
                    continue
                ids.append(f"{meeting_id}_{i}")
                documents.append(text)
                metadatas.append(
                    {
                        "meeting_id": meeting_id,
                        "speaker": seg.get("speaker", "Unknown"),
                        "start": seg.get("start", 0.0),
                        "end": seg.get("end", 0.0),
                    }
                )
            if ids:
                try:
                    self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
                    logger.info(f"Indexed {len(ids)} segments for meeting {meeting_id} in Chroma.")
                except Exception as e:
                    logger.error(f"Chroma upsert failed ({e}). Switching to fallback backend.")
                    self.backend = "fallback"
                    self.collection = None
                    self.client = None
                    self._load_fallback()
                    self._ensure_embedder()
                    self.add_segments(meeting_id, segments)
            return

        # Fallback backend
        self.delete_meeting(meeting_id)
        for i, seg in enumerate(segments):
            text = (seg.get("text") or "").strip()
            if not text:
                continue
            self.documents.append(
                {
                    "id": f"{meeting_id}_{i}",
                    "text": text,
                    "metadata": {
                        "meeting_id": meeting_id,
                        "speaker": seg.get("speaker", "Unknown"),
                        "start": seg.get("start", 0.0),
                        "end": seg.get("end", 0.0),
                    },
                }
            )
        self._rebuild_embeddings()
        self._save_fallback()
        logger.info(f"Indexed {len(segments)} segments for meeting {meeting_id} in fallback index.")

    def search(self, query_text, n_results=5, meeting_id_filter=None):
        if self.backend == "chroma" and self.collection:
            where_filter = {"meeting_id": meeting_id_filter} if meeting_id_filter else None
            try:
                return self.collection.query(query_texts=[query_text], n_results=n_results, where=where_filter)
            except Exception as e:
                logger.error(f"Chroma search failed ({e}). Falling back to local search.")
                self.backend = "fallback"
                self.collection = None
                self.client = None
                self._load_fallback()

        # Fallback search
        if not self.documents:
            return self._to_chroma_shape([], [], [], [])

        candidate_indices = [
            i
            for i, d in enumerate(self.documents)
            if not meeting_id_filter or d["metadata"].get("meeting_id") == meeting_id_filter
        ]
        if not candidate_indices:
            return self._to_chroma_shape([], [], [], [])

        self._ensure_embedder()
        if self.embedder is not None and self.embeddings is not None and len(self.embeddings) == len(self.documents):
            query_vec = self.embedder.encode([query_text])[0]
            sims = np.dot(self.embeddings[candidate_indices], query_vec)
            ranked_local = np.argsort(sims)[::-1][:n_results]
            ranked_indices = [candidate_indices[int(k)] for k in ranked_local]
            distances = [float(1.0 - float(sims[int(k)])) for k in ranked_local]
        else:
            q_terms = set((query_text or "").lower().split())
            scored = []
            for idx in candidate_indices:
                text = (self.documents[idx]["text"] or "").lower()
                overlap = sum(1 for t in q_terms if t and t in text)
                scored.append((idx, float(overlap)))
            scored.sort(key=lambda x: x[1], reverse=True)
            scored = scored[:n_results]
            ranked_indices = [s[0] for s in scored]
            distances = [float(1.0 / (1.0 + s[1])) for s in scored]

        ids = [self.documents[i]["id"] for i in ranked_indices]
        metadatas = [self.documents[i]["metadata"] for i in ranked_indices]
        docs = [self.documents[i]["text"] for i in ranked_indices]
        return self._to_chroma_shape(ids, metadatas, docs, distances)

    def delete_meeting(self, meeting_id):
        if self.backend == "chroma" and self.collection:
            try:
                self.collection.delete(where={"meeting_id": meeting_id})
                logger.info(f"Deleted meeting {meeting_id} from Chroma.")
            except Exception as e:
                logger.error(f"Chroma delete failed: {e}")
            return

        before = len(self.documents)
        self.documents = [d for d in self.documents if d["metadata"].get("meeting_id") != meeting_id]
        if len(self.documents) != before:
            self._rebuild_embeddings()
            self._save_fallback()
            logger.info(f"Deleted meeting {meeting_id} from fallback index.")
