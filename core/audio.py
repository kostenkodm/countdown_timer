"""Fallback alarm tone, generated locally when the original WAV is absent."""
import math
import struct
import wave
from pathlib import Path


def ensure_default_alarm(base_dir, config_dir):
    bundled = Path(base_dir) / "alarm.wav"
    if bundled.is_file():
        return str(bundled)
    source = Path(base_dir) / "sounds" / "alarm.wav"
    if source.is_file():
        return str(source)
    path = Path(config_dir) / "default_alarm.wav"
    if not path.exists():
        rate = 22050
        duration = 0.6
        with wave.open(str(path), "wb") as file:
            file.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            samples = []
            for i in range(int(rate * duration)):
                t = i / rate
                envelope = min(1, t / 0.02, (duration - t) / 0.05)
                value = int(8000 * envelope * math.sin(2 * math.pi * 880 * t))
                samples.append(struct.pack("<h", value))
            file.writeframes(b"".join(samples))
    return str(path)
