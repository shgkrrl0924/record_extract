import os
import socket
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

def _get_ollama():
    """Lazy import ollama; raises helpful error if not installed."""
    try:
        import ollama
        return ollama
    except ImportError:
        raise ImportError(
            "No module named 'ollama'. Install with: pip install ollama\n"
            "Start the backend with project venv: .venv\\Scripts\\python -m uvicorn src.web.backend.main:app"
        )

class Summarizer:
    def __init__(self, model_name=None):
        self.default_model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        # Normalize legacy "llama3" to None → use OLLAMA_MODEL from env
        if model_name and str(model_name).lower() in ("llama3", "llama3:latest"):
            model_name = None
        self.model_name = model_name  # Will be resolved in process() if None
        self.host = os.getenv("OLLAMA_HOST", "http://localhost:11434")

    def is_online(self):
        """Checks if there is an active internet connection."""
        try:
            # Connect to Google's public DNS to check internet
            socket.create_connection(("8.8.8.8", 53), timeout=3)
            return True
        except OSError:
            return False

    def check_connection(self):
        """Checks if Ollama server is running."""
        ollama = _get_ollama()
        try:
            ollama.list()
            return True
        except Exception as e:
            logger.warning(f"Ollama connection failed: {e}")
            return False

    def check_model(self):
        """Checks if the specific model exists, pulls if not (optional)."""
        ollama = _get_ollama()
        target_model = self.model_name or self.default_model
        try:
            response = ollama.list()
            available_models = []
            
            # Handle object-based response (newer ollama lib)
            if hasattr(response, 'models'):
                 available_models = [m.model for m in response.models]
            # Fallback for dict-based response (older ollama lib)
            elif isinstance(response, dict):
                 available_models = [m.get('name') or m.get('model') for m in response.get('models', [])]
            
            found = any(model.startswith(target_model) for model in available_models)
            
            if not found:
                logger.warning(f"Model '{target_model}' not found. Found: {available_models}. You may need to run 'ollama pull {target_model}'")
                return False
            return True
        except:
            return False

    def process(self, transcript_text):
        """
        Generates a summary from the transcript.
        transcript_text: Full string of the meeting.
        """
        # No more Gemini-autodetect; keep it local to Ollama as requested by user env
        if not self.model_name or self.model_name == "auto":
            self.model_name = self.default_model
            logger.info(f"Using local model: {self.model_name}")

        if not self.check_model():
            logger.warning(f"Requested model '{self.model_name}' not found. Falling back to default: {self.default_model}")
            self.model_name = self.default_model
            if not self.check_model():
                return f"Error: Model '{self.model_name}' not found in Ollama."

        if not self.check_connection():
            return "Error: Ollama server is not running."

        # 1. Prepare Prompts
        system_prompt = (
            "You are a professional Meeting Assistant. You provide structured, accurate summaries in Korean.\n"
            "MANDATORY: You must cite the transcript using [Segment #] at the end of every bullet point."
        )

        intermediate_instr = (
            "Summarize this part of the transcript in Korean.\n"
            "MANDATORY: You MUST keep the original [Segment #] markers at the end of every point.\n"
            "Example: '- 회의가 시작되었습니다. [Segment 0]'"
        )

        ollama = _get_ollama()
        logger.info(f"Generating summary using {self.model_name}...")

        # 2. Handle Long Transcripts (Recursive)
        MAX_CHUNK_SIZE = 30000
        OVERLAP = 1000

        def chunk_text(text, size, overlap):
            start = 0
            chunks = []
            while start < len(text):
                end = start + size
                chunk = text[start:end]
                last_newline = chunk.find('\n', size - 200)
                if last_newline != -1 and end < len(text):
                     chunk = text[start:start + last_newline + 1]
                     start += last_newline + 1 - overlap
                else:
                    start += size - overlap
                chunks.append(chunk)
            return chunks

        if len(transcript_text) > MAX_CHUNK_SIZE:
             logger.info(f"Transcript is long ({len(transcript_text)} chars). Using Recursive Summarization.")
             chunks = chunk_text(transcript_text, MAX_CHUNK_SIZE, OVERLAP)
             chunk_summaries = []
             
             for i, chunk in enumerate(chunks):
                 logger.info(f"Summarizing chunk {i+1}/{len(chunks)}...")
                 try:
                     resp = ollama.chat(model=self.model_name, messages=[
                        {'role': 'user', 'content': f"TEXT:\n{chunk}\n\nINSTRUCTION:\n{intermediate_instr}"},
                     ])
                     chunk_summaries.append(resp['message']['content'])
                 except Exception as e:
                     logger.error(f"Chunk {i} failed: {e}")
            
             transcript_text = "Here are partial summaries with original citations:\n\n" + "\n\n".join(chunk_summaries)
        
        # 3. Final Summary Construction
        final_user_message = (
            "You are a Meeting Assistant. Please summarize the meeting below in Korean.\n\n"
            "### RULES:\n"
            "1. Every point in the summary MUST end with a [Segment #] citation from the text.\n"
            "2. Format: ## 1. 요약, ## 2. 주요 논의사항, ## 3. 결정 사항 및 향후 계획.\n"
            "3. If you do not include [Segment #] markers, the summary is useless.\n\n"
            f"TEXT TO SUMMARIZE:\n{transcript_text}\n\n"
            "### FINAL REMINDER:\n"
            "Summarize in Korean. Include [Segment #] at the end of every bullet point."
        )

        try:
            response = ollama.chat(model=self.model_name, messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': final_user_message},
            ])
            summary = response['message']['content']
            logger.info(f"Summary generated (with citations: {'[Segment' in summary})")
            return summary
        except Exception as e:
            logger.error(f"Summarization failed: {e}")
            return f"Error: {e}"
