import traceback
print("Testing PyQt6 -> sounddevice conflict...")
try:
    import faster_whisper
    print("faster_whisper imported FIRST")
    from PyQt6.QtWidgets import QApplication
    print("PyQt6 imported after faster_whisper")
    import sounddevice
    print("sounddevice imported last")
except Exception:
    traceback.print_exc()
