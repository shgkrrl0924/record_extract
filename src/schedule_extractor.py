import logging
import json
import datetime
import os
from ics import Calendar, Event
import ollama
from src.utils import DATA_DIR

logger = logging.getLogger(__name__)

class ScheduleExtractor:
    def __init__(self, model_name=None):
        self.model_name = model_name or os.getenv("OLLAMA_MODEL", "llama3.1:8b")

    def extract_events(self, transcript_text, reference_date=None):
        """
        Extracts schedule events from text using LLM.
        reference_date: datetime.date object (e.g., today)
        """
        if not reference_date:
            reference_date = datetime.date.today()
            
        prompt = f"""
        You are a schedule extraction assistant.
        Identify all future meetings, deadlines, or scheduled events in the following transcript.
        The current date is {reference_date}.
        
        Output strictly valid JSON (list of objects) with these fields:
        - "subject": Title of the event
        - "start_datetime": ISO 8601 format (YYYY-MM-DD HH:MM)
        - "end_datetime": ISO 8601 format (YYYY-MM-DD HH:MM), estimate 1 hour if not specified.
        - "description": Brief context.
        
        If no events are found, output an empty list [].
        Do not output any markdown or explanation, JUST the JSON.
        
        Transcript:
        {transcript_text[:10000]} 
        """
        # Truncate to avoid context limit if needed
        
        try:
            response = ollama.chat(model=self.model_name, messages=[
                {'role': 'user', 'content': prompt},
            ])
            content = response['message']['content']
            
            # Clean up potential markdown code blocks
            content = content.replace("```json", "").replace("```", "").strip()
            
            events_data = json.loads(content)
            logger.info(f"Extracted {len(events_data)} events.")
            return events_data
            
        except Exception as e:
            logger.error(f"Schedule extraction failed: {e}")
            return []

    def create_ics(self, events_data, output_filename=None):
        """
        Creates an .ics file from event data.
        """
        c = Calendar()
        
        count = 0
        for item in events_data:
            try:
                e = Event()
                e.name = item.get("subject", "Meeting")
                e.begin = item.get("start_datetime")
                e.description = item.get("description", "")
                
                # Optional end
                if "end_datetime" in item:
                     e.end = item.get("end_datetime")
                
                c.events.add(e)
                count += 1
            except Exception as e:
                logger.warning(f"Skipping invalid event: {item} - {e}")

        if count > 0:
            if not output_filename:
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                output_filename = DATA_DIR / f"schedule_{timestamp}.ics"
            else:
                output_filename = DATA_DIR / output_filename
                
            with open(output_filename, 'w') as f:
                f.writelines(c.serialize_iter())
            
            logger.info(f"Saved {count} events to {output_filename}")
            return str(output_filename)
            
        return None
