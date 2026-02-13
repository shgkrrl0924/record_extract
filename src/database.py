import sqlite3
import logging
from pathlib import Path
from datetime import datetime
import json

logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """Initialize the database schema."""
        if not self.db_path.parent.exists():
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
        conn = self._get_conn()
        cursor = conn.cursor()
        
        # 1. Meetings Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS meetings (
                id TEXT PRIMARY KEY,
                title TEXT,
                date TEXT,
                duration REAL,
                audio_path TEXT,
                transcript_path TEXT,
                summary TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 2. Speakers Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS speakers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                voiceprint_path TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 3. Segments Table (Optional, for granular text search if not using VectorDB for everything)
        # We will use this for fast full-text search or timeline retrieval
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS segments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id TEXT,
                speaker TEXT,
                start_time REAL,
                end_time REAL,
                text TEXT,
                FOREIGN KEY(meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
            )
        ''')
        
        conn.commit()
        conn.close()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        # Some Windows environments in this project throw disk I/O errors with default journaling.
        cursor.execute("PRAGMA journal_mode = OFF")
        cursor.fetchone()
        cursor.execute("PRAGMA synchronous = OFF")
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA busy_timeout = 5000")
        try:
            cursor.execute("PRAGMA temp_store = MEMORY")
        except sqlite3.OperationalError as e:
            logger.warning(f"Failed to set temp_store=MEMORY: {e}")
        return conn

    def add_meeting(self, meeting_data):
        """
        Add or update a meeting record.
        meeting_data: dict with keys (id, title, date, duration, audio_path, transcript_path, summary)
        """
        conn = self._get_conn()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT OR REPLACE INTO meetings (id, title, date, duration, audio_path, transcript_path, summary)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                meeting_data['id'],
                meeting_data.get('title', 'Untitled Meeting'),
                meeting_data['date'],
                meeting_data.get('duration', 0.0),
                str(meeting_data['audio_path']),
                str(meeting_data.get('transcript_path', '')),
                meeting_data.get('summary', '')
            ))
            conn.commit()
            logger.info(f"Meeting saved to DB: {meeting_data['id']}")
            return True
        except Exception as e:
            logger.error(f"Failed to add meeting: {e}")
            return False
        finally:
            conn.close()

    def get_meeting(self, meeting_id):
        conn = self._get_conn()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None

    def get_all_meetings(self):
        conn = self._get_conn()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM meetings ORDER BY date DESC")
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]

    def delete_meeting(self, meeting_id):
        conn = self._get_conn()
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM meetings WHERE id = ?", (meeting_id,))
            conn.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to delete meeting {meeting_id}: {e}")
            return False
        finally:
            conn.close()

    def save_segments(self, meeting_id, segments):
        """
        Save transcript segments to DB.
        segments: list of dicts {'speaker': str, 'start': float, 'end': float, 'text': str}
        """
        conn = self._get_conn()
        cursor = conn.cursor()
        
        try:
            # Clear existing segments for this meeting (full overwrite)
            cursor.execute("DELETE FROM segments WHERE meeting_id = ?", (meeting_id,))
            
            for seg in segments:
                cursor.execute('''
                    INSERT INTO segments (meeting_id, speaker, start_time, end_time, text)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    meeting_id, 
                    seg.get('speaker', 'Unknown'),
                    seg.get('start', 0.0),
                    seg.get('end', 0.0),
                    seg.get('text', '')
                ))
            conn.commit()
        except Exception as e:
            logger.error(f"Failed to save segments for {meeting_id}: {e}")
        finally:
            conn.close()

    def get_segments(self, meeting_id):
        conn = self._get_conn()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM segments WHERE meeting_id = ? ORDER BY start_time ASC", (meeting_id,))
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]

    def update_meeting_summary(self, meeting_id, summary):
        conn = self._get_conn()
        cursor = conn.cursor()
        try:
            cursor.execute("UPDATE meetings SET summary = ? WHERE id = ?", (summary, meeting_id))
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Failed to update summary for {meeting_id}: {e}")
            return False
        finally:
            conn.close()

    def rename_speaker(self, meeting_id, old_name, new_name):
        conn = self._get_conn()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "UPDATE segments SET speaker = ? WHERE meeting_id = ? AND speaker = ?",
                (new_name, meeting_id, old_name),
            )
            conn.commit()
            return cursor.rowcount
        except Exception as e:
            logger.error(f"Failed to rename speaker for {meeting_id}: {e}")
            raise
        finally:
            conn.close()
