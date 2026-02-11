import asyncio
import websockets
import os
from pathlib import Path

async def test_streaming():
    uri = "ws://localhost:8000/ws/audio"
    recordings_dir = Path("data/recordings")
    
    # Find a sample file to stream
    samples = list(recordings_dir.glob("*.wav"))
    if not samples:
        print("No sample wav files found in data/recordings")
        return
    
    sample_file = samples[0]
    print(f"Streaming sample file: {sample_file}")
    
    try:
        async with websockets.connect(uri) as websocket:
            with open(sample_file, "rb") as f:
                while True:
                    chunk = f.read(4096)
                    if not chunk:
                        break
                    await websocket.send(chunk)
                    await asyncio.sleep(0.01) # Simulate real-time
            print("Finished streaming. Closing connection...")
    except Exception as e:
        print(f"Error during streaming: {e}")

if __name__ == "__main__":
    asyncio.run(test_streaming())
