# Bulb Studio — WiZ bulb control panel

## Run (Windows)
    pip install -r requirements.txt
    python server.py

Open http://localhost:8000 (or http://<laptop-ip>:8000 from your phone on the same Wi-Fi).

First time: click **Find bulbs** → click the IP → **Save**. Or type the IP from the WiZ app (Bulb → Settings → Device info).

## Modes
- Fade / Slow Fade / Breathe / Color Cycle — use Speed slider
- Music Sync — listens to whatever your laptop is playing (no mic). Tune "Beat sens." if it misses or over-fires beats
- Screen Sync — matches the dominant color on your screen. If Netflix shows black, turn off hardware acceleration in Chrome

## Adding new modes
Write `def my_mode(e, stop):` looping until `stop.is_set()`, call `e.bulb.set_rgb(r, g, b, brightness)`,
then `engine.register("key", "Label", my_mode)` in server.py. The UI picks it up automatically.

## Mac notes
- Screen Sync: allow Terminal in System Settings → Privacy & Security → Screen Recording, then restart Terminal.
- Music Sync: macOS can't capture system audio by default. `brew install blackhole-2ch`, then in Audio MIDI Setup
  create a Multi-Output Device (your speakers/AirPods + BlackHole 2ch) and set it as the sound output.
