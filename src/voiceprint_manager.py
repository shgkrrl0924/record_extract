import os
import torch
import numpy as np
import logging
from scipy.spatial.distance import cdist
from pyannote.audio import Inference, Model
from src.utils import DATA_DIR
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

class VoiceprintManager:
    def __init__(self, auth_token=None):
        self.auth_token = auth_token or os.getenv("HUGGINGFACE_TOKEN")
        self.voiceprints_dir = DATA_DIR / "voiceprints"
        self.voiceprints_dir.mkdir(parents=True, exist_ok=True)
        self.model = None
        self.inference = None
        
        # Threshold for cosine similarity (0.0 to 1.0, higher is closer)
        # Note: Scipy cdist returns distance (lower is closer).
        # Cosine Distance = 1 - Cosine Similarity.
        # Threshold 0.4 distance ~= 0.6 similarity.
        self.threshold = 0.4 

    def load_model(self):
        if self.inference is not None:
            return

        if not self.auth_token:
            logger.warning("No HF Token. Voiceprint features disabled.")
            return

        logger.info("Loading Voiceprint Embedding Model...")
        try:
            # Using the fast embedding model from pyannote 3.1
            self.model = Model.from_pretrained("pyannote/wespeaker-voxceleb-resnet34-LM", 
                                             use_auth_token=self.auth_token)
            self.inference = Inference(self.model, window="whole")
            
            if torch.cuda.is_available():
                self.model.to(torch.device("cuda"))
                logger.info("Voiceprint model loaded on GPU.")
            else:
                logger.info("Voiceprint model loaded on CPU.")
                
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")

    def get_embedding(self, audio_path):
        """Computes embedding for an audio file."""
        self.load_model()
        if self.inference is None:
            return None
            
        try:
            # inference() returns (1, D) or (D,)
            embedding = self.inference(audio_path)
            return embedding
        except Exception as e:
            logger.error(f"Error computing embedding: {e}")
            return None

    def enroll_speaker(self, name, audio_path):
        """Saves embedding for a speaker."""
        embedding = self.get_embedding(audio_path)
        if embedding is not None:
            save_path = self.voiceprints_dir / f"{name}.npy"
            np.save(save_path, embedding)
            logger.info(f"Enrolled speaker: {name}")
            return True
        return False

    def identify_speaker(self, audio_path):
        """
        Returns the name of the closest matching speaker or None.
        """
        embedding = self.get_embedding(audio_path)
        if embedding is None:
            return None
            
        # reshaping for cdist (1, D)
        if len(embedding.shape) == 1:
            embedding = embedding.reshape(1, -1)
            
        best_name = None
        min_dist = float("inf")
        
        # Load all enrolled voiceprints
        for f in self.voiceprints_dir.glob("*.npy"):
            name = f.stem
            ref_emb = np.load(f)
            if len(ref_emb.shape) == 1:
                ref_emb = ref_emb.reshape(1, -1)
            
            # Cosine distance
            dist = cdist(embedding, ref_emb, metric="cosine")[0][0]
            
            if dist < min_dist:
                min_dist = dist
                best_name = name
                
        if min_dist < self.threshold:
            logger.info(f"Identified {best_name} (Dist: {min_dist:.4f})")
            return best_name
        else:
            logger.info(f"Unknown Speaker (Closest: {best_name}, Dist: {min_dist:.4f})")
            return None
