
import ollama
import sys

model_name = "llama3.1:8b"
print(f"Testing model: {model_name}")

try:
    response = ollama.chat(model=model_name, messages=[
        {'role': 'user', 'content': 'Hello, are you working? Respond with specific model name.'},
    ])
    print("Success!")
    print(response['message']['content'])
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
