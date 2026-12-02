import random
import sys
import time
from collections import deque

import numpy as np

from effects import hsv

HOP = 1024
WIN = 2048


def open_loopback():
    """Capture whatever the laptop is playing. Returns (rate, read, close)."""
    if sys.platform == "win32":
        import pyaudiowpatch as pyaudio
        p = pyaudio.PyAudio()
        wasapi = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        dev = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
        if not dev.get("isLoopbackDevice"):
            for lb in p.get_loopback_device_info_generator():
                if dev["name"] in lb["name"]:
                    dev = lb
                    break
            else:
                raise RuntimeError("No loopback device found for default speaker")
        rate = int(dev["defaultSampleRate"])
        ch = int(dev["maxInputChannels"])
        stream = p.open(format=pyaudio.paFloat32, channels=ch, rate=rate, input=True,
                        input_device_index=dev["index"], frames_per_buffer=HOP)

        def read():
            if stream.get_read_available() < HOP:
                return None
            raw = stream.read(HOP, exception_on_overflow=False)
            return np.frombuffer(raw, dtype=np.float32).reshape(-1, ch).mean(axis=1)

        def close():
            stream.stop_stream()
            stream.close()
            p.terminate()
        return rate, read, close

    import soundcard as sc
    rate = 48000
    if sys.platform == "darwin":
        mic = next((m for m in sc.all_microphones() if "blackhole" in m.name.lower()), None)
        if mic is None:
            raise RuntimeError("Install BlackHole 2ch to let Music Sync hear your Mac's audio (see README)")
    else:
        mic = sc.get_microphone(id=str(sc.default_speaker().name), include_loopback=True)
    rec = mic.recorder(samplerate=rate, blocksize=512 if sys.platform == "darwin" else HOP)
    rec.__enter__()
    return rate, (lambda: rec.record(numframes=HOP).mean(axis=1)), (lambda: rec.__exit__(None, None, None))


def music_sync(e, stop):
    rate, read, close = open_loopback()
    try:
        buf = np.zeros(WIN, dtype=np.float32)
        window = np.hanning(WIN)
        freqs = np.fft.rfftfreq(WIN, 1 / rate)
        bass = (freqs >= 40) & (freqs <= 180)
        hist = deque(maxlen=int(rate / HOP))
        loud_hist = deque(maxlen=int(rate / HOP) * 4)
        last_beat = 0
        level = 0.0
        hue = random.random()
        e.info.update(beats=0, bpm=0)
        beat_times = deque(maxlen=12)
        while not stop.is_set():
            block = read()
            now = time.time()
            if block is not None:
                buf = np.roll(buf, -len(block))
                buf[-len(block):] = block
                spec = np.abs(np.fft.rfft(buf * window))
                energy = float((spec[bass] ** 2).sum())
                rms = float(np.sqrt((block ** 2).mean()))
                loud_hist.append(rms)
                avg = (sum(hist) / len(hist)) if hist else 0
                hist.append(energy)
                thresh = max(1.05, 1.6 / e.sensitivity)
                if (len(hist) > 10 and energy > avg * thresh and rms > 0.005
                        and now - last_beat > 0.18):
                    last_beat = now
                    beat_times.append(now)
                    level = 1.0
                    hue = (hue + random.uniform(0.15, 0.45)) % 1.0
                    e.info["beats"] += 1
                    if len(beat_times) > 3:
                        gaps = np.diff(beat_times)
                        e.info["bpm"] = int(60 / np.median(gaps))
                    color = hsv(hue) if e.settings["music_style"] == "colors" else e.color
                    e.bulb.set_rgb(*color, e.brightness, force=True)
                    continue
            else:
                time.sleep(0.005)
            peak = max(loud_hist) if loud_hist else 0
            loud = (loud_hist[-1] / peak) if peak > 0 else 0
            floor = 10 + (e.brightness - 10) * (0.15 + 0.35 * loud)
            level *= 0.88
            target = floor + (e.brightness - floor) * level
            s = e.bulb.state
            if abs(target - s["dimming"]) >= 2:
                e.bulb.set_rgb(s["r"], s["g"], s["b"], target)
    finally:
        close()
