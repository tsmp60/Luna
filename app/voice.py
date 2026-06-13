import pyttsx3
import threading
import time

_is_muted = False
_lock = threading.Lock()
_voice_id = None  # cached voice ID so we don't re-search every time

def init():
    """Find and cache the best voice ID at startup."""
    global _voice_id
    try:
        engine = pyttsx3.init()
        voices = engine.getProperty('voices')
        female_voice = next(
            (v for v in voices if 'zira' in v.name.lower() or
             'female' in v.name.lower() or 'woman' in v.name.lower()),
            voices[0] if voices else None
        )
        if female_voice:
            _voice_id = female_voice.id
        engine.stop()
        del engine
    except Exception as e:
        print(f"Voice init error: {e}")

def speak(text: str):
    """Speak text in a background thread, creating a fresh engine each time."""
    if _is_muted:
        return

    def _speak():
        with _lock:
            try:
                time.sleep(1)
                if _is_muted:
                    return
                # Fresh engine every time — fixes Windows one-shot bug
                engine = pyttsx3.init()
                if _voice_id:
                    engine.setProperty('voice', _voice_id)
                engine.setProperty('rate', 175)
                engine.setProperty('volume', 1.0)
                engine.say(text)
                engine.runAndWait()
                engine.stop()
                del engine
            except Exception as e:
                print(f"Voice speak error: {e}")

    threading.Thread(target=_speak, daemon=True).start()

def stop():
    """Nothing to stop — each speak() manages its own engine."""
    pass

def set_muted(muted: bool):
    global _is_muted
    _is_muted = muted

def is_muted() -> bool:
    return _is_muted