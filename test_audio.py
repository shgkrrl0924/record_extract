import traceback
print("Testing imports...")
try:
    import sounddevice
    print("sounddevice: OK")
    import faster_whisper
    print("faster_whisper: OK")
    # import pyannote.audio # Note: This might be heavy/slow
    # print("pyannote.audio: OK")
except Exception:
    traceback.print_exc()
