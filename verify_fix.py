
import os
import sys

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

from src.schedule_extractor import ScheduleExtractor

def test_default_model():
    print("Testing ScheduleExtractor default model...")
    extractor = ScheduleExtractor()
    print(f"Default model: {extractor.model_name}")
    
    expected = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    if extractor.model_name == expected:
        print("PASS: Default model matches expected value.")
    else:
        print(f"FAIL: Expected {expected}, got {extractor.model_name}")

if __name__ == "__main__":
    test_default_model()
