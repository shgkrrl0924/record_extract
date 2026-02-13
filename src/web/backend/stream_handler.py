import logging
import asyncio
import numpy as np
from fastapi import WebSocket, WebSocketDisconnect
from typing import List, Optional, TYPE_CHECKING
from pathlib import Path
from datetime import datetime
import tempfile
import os
import wave

from src.vad_processor import VadProcessor
from src.database import DatabaseManager
from src.vector_db import VectorDB
from src.meeting_service import MeetingService

if TYPE_CHECKING:
    from src.voiceprint_manager import VoiceprintManager

logger = logging.getLogger(__name__)

class StreamManager:
    def __init__(self):
        # Global Transcriber instance to avoid reloading model
        # Upgraded to large-v3 for better accuracy as requested
        from src.transcriber import Transcriber
        self.transcriber = Transcriber(model_size="large-v3")
        self.active_connections: List[WebSocket] = []
        
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total: {len(self.active_connections)}")

    def _segment_to_temp_wav(self, segment_audio: np.ndarray, sample_rate: int = 16000) -> Optional[str]:
        if segment_audio.size == 0:
            return None

        tmp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_path = tmp_file.name
        tmp_file.close()
        try:
            int16_audio = np.clip(segment_audio, -1.0, 1.0)
            int16_audio = (int16_audio * 32767).astype(np.int16)
            with wave.open(tmp_path, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(sample_rate)
                wav_file.writeframes(int16_audio.tobytes())
            return tmp_path
        except Exception:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            return None

    def _identify_speaker(
        self,
        voiceprint_manager: Optional["VoiceprintManager"],
        audio_buffer: np.ndarray,
        seg_start: float,
        seg_end: float,
        sample_rate: int = 16000,
    ) -> str:
        if voiceprint_manager is None:
            return "SPEAKER_00"
        if seg_end <= seg_start:
            return "SPEAKER_00"

        start_idx = max(0, int(seg_start * sample_rate))
        end_idx = min(len(audio_buffer), int(seg_end * sample_rate))
        if end_idx - start_idx < int(0.4 * sample_rate):
            return "SPEAKER_00"

        segment_audio = audio_buffer[start_idx:end_idx]
        tmp_wav_path = self._segment_to_temp_wav(segment_audio, sample_rate=sample_rate)
        if not tmp_wav_path:
            return "SPEAKER_00"

        try:
            identified = voiceprint_manager.identify_speaker(tmp_wav_path)
            return identified or "SPEAKER_00"
        except Exception:
            return "SPEAKER_00"
        finally:
            try:
                os.remove(tmp_wav_path)
            except OSError:
                pass

    async def handle_stream(self, websocket: WebSocket):
        await self.connect(websocket)
        
        # Per-connection state
        vad = VadProcessor()
        audio_buffer = np.array([], dtype=np.float32)
        audio_buffer_start_sample: Optional[int] = None
        sample_cursor = 0
        full_transcript = []

        # Setup storage managers
        BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
        DATA_DIR = BASE_DIR / "data"
        RECORDINGS_DIR = DATA_DIR / "recordings"
        if not RECORDINGS_DIR.exists():
            RECORDINGS_DIR.mkdir(parents=True)

        db_path = Path(os.getenv("MEETING_DB_PATH", str(DATA_DIR / "meeting_db.sqlite")))
        db_manager = DatabaseManager(db_path)
        vector_db = VectorDB(DATA_DIR / "chroma_db")
        meeting_service = MeetingService(db_manager, vector_db)

        # Setup voiceprint identification if enrolled speakers exist
        voiceprint_dir = DATA_DIR / "voiceprints"
        has_enrolled = voiceprint_dir.exists() and any(voiceprint_dir.glob("*.npy"))
        if has_enrolled:
            from src.voiceprint_manager import VoiceprintManager
            voiceprint_manager = VoiceprintManager()
        else:
            voiceprint_manager = None

        meeting_id = f"meeting_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        filename = f"{meeting_id}.wav"
        file_path = RECORDINGS_DIR / filename
        
        # Send Meeting ID to client so they can handle discard (delete) logic
        await websocket.send_json({
            "type": "session_id",
            "id": meeting_id
        })
        
        # WAV file setup (16kHz, Mono, 16-bit PCM)
        wav_file = wave.open(str(file_path), 'wb')
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2) # 16-bit
        wav_file.setframerate(16000)
        
        start_time = datetime.now()
        
        try:
            while True:
                # Expecting raw bytes (float32) from frontend
                data = await websocket.receive_bytes()
                
                # 1. Write to WAV (Convert float32 -> int16)
                chunk_float = np.frombuffer(data, dtype=np.float32)
                chunk_int16 = (chunk_float * 32767).astype(np.int16)
                wav_file.writeframes(chunk_int16.tobytes())
                chunk_start_sample = sample_cursor
                sample_cursor += len(chunk_float)
                
                # 2. VAD & Transcribe
                is_speech = vad.process_chunk(chunk_float)
                
                if is_speech:
                    if audio_buffer_start_sample is None:
                        audio_buffer_start_sample = chunk_start_sample
                    audio_buffer = np.concatenate((audio_buffer, chunk_float))
                
                should_transcribe = False
                if len(audio_buffer) > 0:
                    if not is_speech and len(audio_buffer) > 16000 * 0.5: 
                        should_transcribe = True
                    elif len(audio_buffer) > 16000 * 5: 
                        should_transcribe = True
                        
                if should_transcribe:
                    logger.info(f"Transcribing buffer size: {len(audio_buffer)}")
                    
                    loop = asyncio.get_event_loop()
                    segments = await loop.run_in_executor(
                        None, 
                        self.transcriber.process, 
                        audio_buffer
                    )
                    
                    if segments:
                        text = " ".join([seg['text'] for seg in segments])
                        if text.strip():
                            # Send to frontend
                            await websocket.send_json({
                                "type": "transcript",
                                "text": text,
                                "is_final": True
                            })

                            base_sec = (audio_buffer_start_sample or 0) / 16000.0
                            for seg in segments:
                                seg_start = float(seg.get("start", 0.0))
                                seg_end = float(seg.get("end", seg_start))
                                speaker_name = self._identify_speaker(
                                    voiceprint_manager,
                                    audio_buffer,
                                    seg_start,
                                    seg_end,
                                    sample_rate=16000,
                                )
                                full_transcript.append({
                                    "speaker": speaker_name,
                                    "text": seg['text'],
                                    "start": base_sec + seg_start,
                                    "end": base_sec + seg_end
                                })
                    
                    audio_buffer = np.array([], dtype=np.float32)
                    audio_buffer_start_sample = None
                    
        except WebSocketDisconnect:
            logger.info("Client disconnected, saving meeting...")
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
        finally:
            self.disconnect(websocket)
            
            # Finalize WAV
            try:
                wav_file.close()
            except:
                pass
                
            # Calculate Duration
            duration = (datetime.now() - start_time).total_seconds()
            
            # Save to DB
            try:
                # Create Meeting Record
                summary = "Live Recording" 
                
                # Generate a simple summary from transcript if empty
                if not summary and full_transcript:
                    summary = " ".join([t['text'] for t in full_transcript])[:100] + "..."

                meeting_service.save_meeting(
                    str(file_path),
                    full_transcript,
                    summary,
                    title=meeting_id
                )
                    
                logger.info(f"Meeting {meeting_id} saved successfully.")
                
            except Exception as e:
                logger.error(f"Failed to save meeting record: {e}")
