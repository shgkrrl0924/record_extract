import logging
import gc
import os

try:
    import torch
except Exception:
    torch = None

logger = logging.getLogger(__name__)

class SequentialPipeline:
    def __init__(self, meeting_service=None):
        self.meeting_service = meeting_service
        self.diarizer = None
        self.transcriber = None
        self.summarizer = None

    def clear_vram(self):
        """Forcefully clears VRAM."""
        gc.collect()
        if torch is not None and torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
        logger.info("VRAM cleared.")

    def align_transcription(self, transcript_segments, diarization_segments):
        """
        Maps speaker labels from diarization to transcript segments based on time overlap.
        Simple logic: Assign speaker with max overlap for each segment.
        """
        if not diarization_segments:
            return transcript_segments

        aligned_result = []
        for t_seg in transcript_segments:
            t_start = t_seg.get("start", 0.0)
            t_end = t_seg.get("end", 0.0)
            
            # Find overlapping speakers
            overlaps = {}
            for d_seg in diarization_segments:
                # Calculate overlap duration
                overlap_start = max(t_start, d_seg['start'])
                overlap_end = min(t_end, d_seg['end'])
                duration = max(0, overlap_end - overlap_start)
                
                if duration > 0:
                    spk = d_seg.get("speaker", "Unknown")
                    overlaps[spk] = overlaps.get(spk, 0.0) + duration

            best_speaker = max(overlaps, key=overlaps.get) if overlaps else t_seg.get("speaker", "Unknown")
            aligned_result.append({
                "start": t_start,
                "end": t_end,
                "text": t_seg.get("text", ""),
                "speaker": best_speaker
            })

        return aligned_result

    def run(self, audio_path, num_speakers=None, model_name=None):
        """
        Run the full sequential pipeline.
        Returns: (final_script, summary_text, schedule_path)
        """
        logger.info(f"Starting pipeline for {audio_path}")
        final_script = []
        diarization_result = []
        schedule_path = None

        if not os.path.exists(audio_path):
            logger.error(f"Audio file not found: {audio_path}")
            return [], "Transcription Failed", None

        # Step 1: Diarization (optional)
        try:
            from src.diarizer import Diarizer
            self.diarizer = Diarizer()
            diarization_result = self.diarizer.process_audio(audio_path)
        except Exception as e:
            logger.warning(f"Diarization step skipped: {e}")
            diarization_result = []
        finally:
            self.diarizer = None
            self.clear_vram()

        # Step 2: Transcription
        transcript_result = []
        try:
            from src.vocabulary_manager import VocabularyManager
            from src.transcriber import Transcriber

            vocab_prompt = VocabularyManager().get_prompt_text()
            if vocab_prompt:
                logger.info(f"Using custom vocabulary: {vocab_prompt}")

            whisper_model = os.getenv("WHISPER_MODEL", "medium")
            self.transcriber = Transcriber(model_size=whisper_model)
            transcript_result = self.transcriber.process(
                audio_path,
                initial_prompt=vocab_prompt or None,
            )
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return [], "Transcription Failed", None
        finally:
            if self.transcriber is not None:
                try:
                    self.transcriber.unload_model()
                except Exception:
                    pass
            self.transcriber = None
            self.clear_vram()

        # Step 3: Alignment (CPU)
        if diarization_result:
            logger.info("Aligning speakers...")
            final_script = self.align_transcription(transcript_result, diarization_result)
        else:
            logger.info("No diarization data. Using raw transcript.")
            final_script = transcript_result

        # Build Full Text for Summary with Indices for Citation
        full_text = "\n".join([f"[Segment {i}][{s.get('speaker', 'Unknown')}]: {s['text']}" for i, s in enumerate(final_script)])

        # Step 4: Summarization (Optional)
        summary_text = "Summarization skipped or failed."
        try:
            from src.summarizer import Summarizer
            self.summarizer = Summarizer(model_name=model_name)
            summary_text = self.summarizer.process(full_text)
        except Exception as e:
            logger.error(f"Summarization step failed: {e}")
            summary_text = f"Error: {e}"
        finally:
            self.summarizer = None
            self.clear_vram()

        # Step 5: Indexing (RAG)
        try:
            from src.rag_engine import RagEngine
            from datetime import datetime
            logger.info("Indexing meeting for Search...")
            rag = RagEngine()
            # Use filename as ID and current date as metadata
            meeting_id = os.path.basename(audio_path)
            metadata = {"date": str(datetime.now().date()), "title": meeting_id}
            rag.index_meeting(meeting_id, full_text, metadata)
        except Exception as e:
            logger.error(f"Indexing failed: {e}")

        # Step 6: Schedule Extraction
        try:
            from src.schedule_extractor import ScheduleExtractor
            logger.info("Extracting Schedule...")
            extractor = ScheduleExtractor(model_name=model_name)
            events = extractor.extract_events(full_text)
            if events:
                schedule_path = extractor.create_ics(events)
                logger.info(f"Schedule created: {schedule_path}")
        except Exception as e:
            logger.error(f"Schedule extraction failed: {e}")

        logger.info("Pipeline Complete.")
        return final_script, summary_text, schedule_path
