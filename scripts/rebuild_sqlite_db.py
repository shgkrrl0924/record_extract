import sys
import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.append(str(BASE_DIR))

from src.database import DatabaseManager
from src.utils import DATA_DIR, RECORDINGS_DIR


def is_sqlite_usable(db_path: Path) -> bool:
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode = OFF")
        cur.fetchone()
        cur.execute("CREATE TABLE IF NOT EXISTS __probe (x INTEGER)")
        cur.execute("DROP TABLE __probe")
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False


def backup_existing_db(db_path: Path) -> Path | None:
    if not db_path.exists():
        return None

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = db_path.with_name(f"{db_path.stem}.backup_{ts}{db_path.suffix}")
    shutil.copy2(db_path, backup_path)

    # Remove potential stale journal/wal files from corrupted state.
    for suffix in (".sqlite-journal", ".sqlite-wal", ".sqlite-shm"):
        p = db_path.with_name(db_path.name.replace(".sqlite", suffix))
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass

    try:
        db_path.unlink()
    except OSError:
        pass

    return backup_path


def load_sidecar_json(json_path: Path) -> dict:
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


def infer_audio_path(meeting_id: str, json_path: Path) -> Path | None:
    candidates = [
        RECORDINGS_DIR / f"{meeting_id}.wav",
        RECORDINGS_DIR / f"{meeting_id}.webm",
        RECORDINGS_DIR / f"{meeting_id}.mp3",
        RECORDINGS_DIR / f"{meeting_id}.m4a",
        json_path.with_suffix(".wav"),
        json_path.with_suffix(".webm"),
        json_path.with_suffix(".mp3"),
        json_path.with_suffix(".m4a"),
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def normalize_segments(raw_segments: list) -> list:
    out = []
    for seg in raw_segments or []:
        out.append(
            {
                "speaker": seg.get("speaker", "Unknown"),
                "start": float(seg.get("start", seg.get("start_time", 0.0)) or 0.0),
                "end": float(seg.get("end", seg.get("end_time", 0.0)) or 0.0),
                "text": seg.get("text", ""),
            }
        )
    return out


def rebuild():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    db_path = DATA_DIR / f"meeting_db_recovered_{ts}.sqlite"
    backup_path = None

    db = DatabaseManager(db_path)
    imported = 0
    skipped = 0

    json_files = sorted(RECORDINGS_DIR.glob("*.json"))
    for json_file in json_files:
        try:
            payload = load_sidecar_json(json_file)
            meeting_id = payload.get("meeting_id") or json_file.stem
            transcript = normalize_segments(payload.get("transcript", []))

            duration = payload.get("duration", 0.0)
            if not duration and transcript:
                duration = max((seg.get("end", 0.0) for seg in transcript), default=0.0)

            date_str = payload.get("date")
            if not date_str:
                date_str = datetime.fromtimestamp(json_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

            audio_path = infer_audio_path(meeting_id, json_file)
            if audio_path is None:
                skipped += 1
                continue

            db.add_meeting(
                {
                    "id": meeting_id,
                    "title": payload.get("title", f"Meeting {meeting_id}"),
                    "date": date_str,
                    "duration": float(duration or 0.0),
                    "audio_path": str(audio_path),
                    "transcript_path": str(json_file),
                    "summary": payload.get("summary", ""),
                }
            )
            db.save_segments(meeting_id, transcript)
            imported += 1
        except Exception:
            skipped += 1

    # Add audio-only meetings that have no sidecar JSON.
    for audio_file in sorted(RECORDINGS_DIR.glob("*.wav")) + sorted(RECORDINGS_DIR.glob("*.webm")):
        meeting_id = audio_file.stem
        if db.get_meeting(meeting_id):
            continue
        date_str = datetime.fromtimestamp(audio_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        db.add_meeting(
            {
                "id": meeting_id,
                "title": f"Meeting {meeting_id}",
                "date": date_str,
                "duration": 0.0,
                "audio_path": str(audio_file),
                "transcript_path": "",
                "summary": "",
            }
        )

    print(f"db_path={db_path}")
    print(f"set_env=MEETING_DB_PATH={db_path}")
    print(f"backup={backup_path if backup_path else 'none'}")
    print(f"imported_json={imported}")
    print(f"skipped_json={skipped}")
    print("rebuild_done")


if __name__ == "__main__":
    rebuild()
