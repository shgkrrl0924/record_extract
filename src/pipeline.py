import logging
import gc
import torch
import os
from src.utils import MODELS_DIR

logger = logging.getLogger(__name__)

class SequentialPipeline:
    def __init__(self):
        self.diarizer = None
        self.transcriber = None
        self.summarizer = None

    def clear_vram(self):
        """Forcefully clears VRAM."""
        gc.collect()
        if torch.cuda.is_available():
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
            t_start = t_seg['start']
            t_end = t_seg['end']
            
            # Find overlapping speakers
            overlaps = {}
            for d_seg in diarization_segments:
                # Calculate overlap duration
                overlap_start = max(t_start, d_seg['start'])
                overlap_end = min(t_end, d_seg['end'])
                duration = max(0, overlap_end - overlap_start)
                
                if duration > 0:
                    speaker = d_seg['speaker']
                    overlaps[speaker] = overlaps.get(speaker, 0) + duration
            
            # Assign best speaker
            best_speaker = "Unknown"
            if overlaps:
                raw_speaker = max(overlaps, key=overlaps.get)
                # Convert SPEAKER_00 -> unknown_1
                if raw_speaker.startswith("SPEAKER_"):
                    try:
                        num = int(raw_speaker.split('_')[1])
                        best_speaker = f"unknown_{num + 1}"
                    except:
                        best_speaker = raw_speaker
                else:
                    best_speaker = raw_speaker
            
            t_seg['speaker'] = best_speaker
            aligned_result.append(t_seg)
            
        return aligned_result

    def run(self, audio_path, num_speakers=None, model_name=None):
        logger.info("Starting Sequential Pipeline...")
        final_script = []
        full_text = ""

        # Step 1: Diarization (Optional)
        diarization_result = []
        try:
            from src.diarizer import Diarizer
            self.diarizer = Diarizer()
            # process() handles token check internally
            diarization_result = self.diarizer.process(audio_path, num_speakers)
            del self.diarizer
            self.clear_vram()
        except Exception as e:
            logger.error(f"Diarization step skipped/failed: {e}")

        # Step 1.5: Voiceprint Matching (Optional)
        if diarization_result:
            try:
                from src.voiceprint_manager import VoiceprintManager
                import soundfile as sf
                
                logger.info("Starting Voiceprint Matching...")
                vp_manager = VoiceprintManager()
                
                # We need to map "Speaker 0" -> "Real Name"
                # Strategy: Take the longest segment for each speaker, identify it.
                speaker_map = {}
                
                # Group segments by speaker
                speaker_segments = {}
                for seg in diarization_result:
                    speaker = seg['speaker']
                    duration = seg['end'] - seg['start']
                    if speaker not in speaker_segments:
                        speaker_segments[speaker] = []
                    speaker_segments[speaker].append((duration, seg['start'], seg['end']))
                
                # Load audio once
                data, samplerate = sf.read(audio_path)
                
                for speaker, segments in speaker_segments.items():
                    # Get longest segment
                    longest = max(segments, key=lambda x: x[0])
                    start_sample = int(longest[1] * samplerate)
                    end_sample = int(longest[2] * samplerate)
                    
                    # Extract audio (save to temp)
                    segment_audio = data[start_sample:end_sample]
                    temp_path = DATA_DIR / f"temp_{speaker}.wav"
                    sf.write(temp_path, segment_audio, samplerate)
                    
                    # Identify
                    real_name = vp_manager.identify_speaker(temp_path)
                    
                    # Cleanup
                    if temp_path.exists():
                        os.remove(temp_path)
                        
                    if real_name:
                        speaker_map[speaker] = real_name
                        
                # Apply mapping
                if speaker_map:
                    for seg in diarization_result:
                        if seg['speaker'] in speaker_map:
                            seg['speaker'] = speaker_map[seg['speaker']]
                    logger.info(f"Voiceprint matched: {speaker_map}")
                
                del vp_manager
                self.clear_vram()
                
            except Exception as e:
                logger.error(f"Voiceprint matching failed: {e}")

        # Step 2: Transcription
        transcript_result = []
        try:
            from src.transcriber import Transcriber
            from src.vocabulary_manager import VocabularyManager
            
            # Load Vocabulary for prompt
            vocab_manager = VocabularyManager()
            vocab_prompt = vocab_manager.get_prompt_text()
            if vocab_prompt:
                logger.info(f"Using Custom Vocabulary: {vocab_prompt}")
            
            whisper_model = os.getenv("WHISPER_MODEL", "medium")
            self.transcriber = Transcriber(model_size=whisper_model)
            transcript_result = self.transcriber.process(audio_path, initial_prompt=vocab_prompt)
            del self.transcriber
            self.clear_vram()
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return [], "Transcription Failed"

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
            del self.summarizer
            self.clear_vram()
        except Exception as e:
            logger.error(f"Summarization step failed: {e}")
            summary_text = f"Error: {e}"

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
            del rag
            # clear_vram not strictly needed if CPU used, but good practice
        except Exception as e:
            logger.error(f"Indexing failed: {e}")

        # Step 6: Schedule Extraction
        schedule_path = None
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
