from fastapi import APIRouter, HTTPException, Body
from pathlib import Path
import os
import logging
from src.utils import RECORDINGS_DIR, DATA_DIR

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/meetings", tags=["meetings"])

@router.get("/")
async def list_meetings():
    """List all recording files (.wav and .webm)."""
    if not RECORDINGS_DIR.exists():
        return []
    
    # Support both formats
    files = []
    for ext in ["*.wav", "*.webm"]:
        files.extend(list(RECORDINGS_DIR.glob(ext)))
    
    files = sorted(files, key=os.path.getmtime, reverse=True)
    
    result = []
    for f in files:
        # Check if transcript exists
        json_path = f.with_suffix(".json")
        result.append({
            "filename": f.name,
            "created_at": f.stat().st_mtime,
            "size": f.stat().st_size,
            "has_transcript": json_path.exists()
        })
    return result

@router.post("/{filename}/re-summarize")
async def re_summarize(filename: str, model_name: str | None = None):
    """Re-run summarization for a meeting that already has a transcript."""
    from src.summarizer import Summarizer
    import json

    audio_path = RECORDINGS_DIR / filename
    json_path = audio_path.with_suffix(".json")

    if not json_path.exists():
        raise HTTPException(status_code=404, detail="Transcript not found for this meeting.")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    transcript = data.get("transcript", [])
    if not transcript:
        raise HTTPException(status_code=400, detail="No transcript to summarize.")

    full_text = "\n".join([f"[Segment {i}][{s.get('speaker', 'Unknown')}]: {s['text']}" for i, s in enumerate(transcript)])
    summarizer = Summarizer(model_name=model_name)
    summary = summarizer.process(full_text)
    data["summary"] = summary
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return {"status": "success", "summary": summary}


@router.get("/{filename}/transcript")
async def get_transcript(filename: str):
    """Get the transcript for a meeting from its sidecar JSON."""
    audio_path = RECORDINGS_DIR / filename
    json_path = audio_path.with_suffix(".json")
    
    if not json_path.exists():
        raise HTTPException(status_code=404, detail="Transcript not found for this meeting.")
    
    import json
    with open(json_path, "r", encoding='utf-8') as f:
        data = json.load(f)
    
    # Add audio_filename to legacy data if missing or just return metadata
    # We can determine the audio file by checking extensions
    audio_filename = filename
    if not (audio_path.exists()): 
        # try valid extensions
        for ext in ['.wav', '.webm', '.mp3', '.m4a']:
            if (audio_path.parent / (audio_path.stem + ext)).exists():
                audio_filename = audio_path.stem + ext
                break
    
    return {**data, "audio_filename": audio_filename}

@router.post("/{filename}/rename-speaker")
async def rename_speaker(filename: str, payload: dict = Body(...)):
    """Rename a speaker in the meeting's transcript."""
    old_name = payload.get("old_name", "").strip()
    new_name = payload.get("new_name", "").strip()
    
    logger.info(f"Rename Speaker Request: filename={filename}, old_name='{old_name}', new_name='{new_name}'")
    
    if not old_name or not new_name:
        logger.warning(f"Rename Speaker Rejected: Missing names. Payload: {payload}")
        raise HTTPException(status_code=400, detail="old_name and new_name are required.")
    
    audio_path = RECORDINGS_DIR / filename
    json_path = audio_path.with_suffix(".json")
    
    if not json_path.exists():
        raise HTTPException(status_code=404, detail="Transcript not found.")
    
    import json
    try:
        with open(json_path, "r", encoding='utf-8') as f:
            data = json.load(f)
        
        # Update speaker names in transcript
        count = 0
        for segment in data.get("transcript", []):
            current_speaker = segment.get("speaker") or "Unknown"
            if current_speaker == old_name:
                segment["speaker"] = new_name
                count += 1
        
        # Save updated JSON
        with open(json_path, "w", encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        return {"status": "success", "message": f"Renamed {old_name} to {new_name} in {count} segments."}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to rename speaker: {str(e)}")

@router.get("/{filename}/waveform")
async def get_waveform(filename: str):
    """
    Returns a downsampled waveform array (0.0 to 1.0) for visualization.
    """
    import numpy as np
    import scipy.io.wavfile as wav
    
    audio_path = RECORDINGS_DIR / filename
    
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found")

    # If not wav, try to find wav counterpart
    if audio_path.suffix != ".wav":
        wav_candidate = audio_path.with_suffix(".wav")
        if wav_candidate.exists():
            audio_path = wav_candidate
        else:
            # Try to convert webm/etc to wav using ffmpeg
            import asyncio
            import subprocess
            print(f"Converting {audio_path.name} to .wav for waveform generation...")
            try:
                # ffmpeg -i input.webm -ac 1 -ar 16000 output.wav
                process = await asyncio.create_subprocess_exec(
                    "ffmpeg", "-y", "-i", str(audio_path), 
                    "-ac", "1", "-ar", "16000", 
                    str(wav_candidate),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                await process.wait()
                
                if process.returncode != 0:
                    raise Exception(f"FFmpeg exited with code {process.returncode}")
                
                audio_path = wav_candidate
            except Exception as e:
                print(f"FFmpeg conversion failed: {e}")
                # Fallback to mock only if conversion fails
                return {"data": [0.1, 0.2, 0.3, 0.2, 0.1] * 20, "duration": 0, "error": "Conversion failed"}
        
    try:
        sample_rate, data = wav.read(str(audio_path))
        
        # Determine duration
        duration = len(data) / sample_rate
        
        # Target points (e.g., 200 points for the UI bar)
        TARGET_POINTS = 200
        
        # Handle simple array
        if len(data.shape) > 1:
            data = data[:, 0] # Take first channel if stereo
            
        # Coarse downsampling
        step = max(1, len(data) // TARGET_POINTS)
        downsampled = data[::step]
        
        # Normalize to 0-1
        max_val = np.max(np.abs(downsampled))
        if max_val > 0:
            norm_data = (np.abs(downsampled) / max_val).tolist()
        else:
            norm_data = [0] * len(downsampled)
            
        # Ensure exact length
        if len(norm_data) > TARGET_POINTS:
            norm_data = norm_data[:TARGET_POINTS]
            
        return {"data": norm_data, "duration": duration}
        
    except Exception as e:
        print(f"Waveform error: {e}")
        # Return empty data instead of crash so UI can handle it gracefully
        return {"data": [], "duration": 0, "error": str(e)}

@router.patch("/{filename}/transcript")
async def save_transcript(filename: str, payload: dict = Body(...)):
    """Save (update) transcript and/or summary for a meeting."""
    audio_path = RECORDINGS_DIR / filename
    json_path = audio_path.with_suffix(".json")
    if not json_path.exists():
        raise HTTPException(status_code=404, detail="Transcript not found for this meeting.")
    transcript = payload.get("transcript")
    summary = payload.get("summary")
    if transcript is None and summary is None:
        raise HTTPException(status_code=400, detail="At least one of 'transcript' or 'summary' is required.")
    import json
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if transcript is not None:
            data["transcript"] = transcript
        if summary is not None:
            data["summary"] = summary
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return {"status": "success", "message": "Saved."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save: {e}")


@router.post("/{filename}/rename")
async def rename_meeting(filename: str, payload: dict = Body(...)):
    """Rename a meeting file and its associated JSON data."""
    new_name = payload.get("new_name")
    if not new_name:
        raise HTTPException(status_code=400, detail="new_name is required.")
    
    # Ensure new_name has a safe format (no paths)
    new_name = os.path.basename(new_name)
    
    # Determine extensions
    old_audio_path = RECORDINGS_DIR / filename
    ext = old_audio_path.suffix
    
    if not ext in [".wav", ".webm"]:
        raise HTTPException(status_code=400, detail="Invalid file type.")

    # Prepare new names
    new_audio_filename = str(new_name)
    if not new_audio_filename.endswith(ext):
        new_audio_filename += ext
    
    new_audio_path = RECORDINGS_DIR / new_audio_filename
    
    if new_audio_path.exists():
        raise HTTPException(status_code=400, detail="A file with that name already exists.")

    old_json_path = old_audio_path.with_suffix(".json")
    new_json_path = new_audio_path.with_suffix(".json")

    try:
        # 1. Rename Audio File
        os.rename(old_audio_path, new_audio_path)
        
        # 2. Rename JSON File if exists
        if old_json_path.exists():
            os.rename(old_json_path, new_json_path)
            
        return {
            "status": "success", 
            "old_name": filename, 
            "new_name": new_audio_filename
        }
    except Exception as e:
        # Revert if possible? (Simplicity: just error out for now)
        raise HTTPException(status_code=500, detail=f"Failed to rename file: {e}")
