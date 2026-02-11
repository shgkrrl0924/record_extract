import ollama
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DebugOllama")

try:
    models = ollama.list()
    print("Ollama List Output Type:", type(models))
    print("Ollama List Output:", models)
    
    if isinstance(models, dict):
        print("Keys:", models.keys())
        if 'models' in models:
            for m in models['models']:
                print(f"Model: {m.get('name')} - Type: {type(m.get('name'))}")
except Exception as e:
    print(f"Error: {e}")
