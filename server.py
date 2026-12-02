import json
import threading
import traceback
from pathlib import Path

import uvicorn
from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse

import effects
from bulb import Bulb

ROOT = Path(__file__).parent
CONFIG = ROOT / "config.json"


class Engine:
    def __init__(self, bulb):
        self.bulb = bulb
        self.settings = {"color": [255, 90, 30], "brightness": 80, "speed": 1.0,
                         "sensitivity": 1.0, "monitor": 1, "music_style": "colors",
                         "screen_react": 0.5}
        self.palette = [(255, 0, 60), (255, 120, 0), (255, 220, 0), (0, 255, 120),
                        (0, 180, 255), (90, 0, 255), (255, 0, 200)]
        self.modes = {}
        self.mode = None
        self.info = {}
        self._stop = threading.Event()
        self._thread = None

    color = property(lambda s: s.settings["color"])
    brightness = property(lambda s: s.settings["brightness"])
    speed = property(lambda s: max(0.1, float(s.settings["speed"])))
    sensitivity = property(lambda s: max(0.3, float(s.settings["sensitivity"])))

    def register(self, key, label, fn):
        self.modes[key] = (label, fn)

    def start(self, key):
        if key not in self.modes:
            raise KeyError(key)
        self.stop()
        stop = self._stop = threading.Event()
        self.mode = key
        fn = self.modes[key][1]

        def run():
            try:
                fn(self, stop)
            except Exception as ex:
                traceback.print_exc()
                self.info["error"] = f"{self.modes[key][0]} failed: {ex}"
                if not stop.is_set():
                    self.mode = None

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        self._thread = None
        self.mode = None
        self.info = {}


def load_config():
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return {"bulbs": []}


def save_config(cfg):
    CONFIG.write_text(json.dumps(cfg, indent=2))


def lazy(module, name):
    def run(e, stop):
        mod = __import__(module)
        getattr(mod, name)(e, stop)
    return run


cfg = load_config()
bulb = Bulb(cfg.get("bulbs", []))
engine = Engine(bulb)
engine.register("fade", "Fade", effects.make_fade(20))
engine.register("slow_fade", "Slow Fade", effects.make_fade(90))
engine.register("breathe", "Breathe", effects.breathe)
engine.register("cycle", "Color Cycle", effects.cycle)
engine.register("music", "Music Sync", lazy("music", "music_sync"))
engine.register("screen", "Screen Sync", lazy("screen", "screen_sync"))

online = {}


def pinger():
    while True:
        if bulb.ips:
            res = bulb.ping()
            online.clear()
            online.update({ip: r is not None for ip, r in res.items()})
        threading.Event().wait(5)


threading.Thread(target=pinger, daemon=True).start()

app = FastAPI(title="Bulb Studio")


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/status")
def status():
    return {"bulbs": bulb.ips, "online": online, "state": bulb.state, "mode": engine.mode,
            "settings": engine.settings, "info": engine.info,
            "modes": [{"key": k, "label": v[0]} for k, v in engine.modes.items()]}


@app.post("/api/power")
def power(p: dict = Body(...)):
    if not p.get("on"):
        engine.stop()
    bulb.power(p.get("on", True))
    return status()


@app.post("/api/color")
def color(p: dict = Body(...)):
    rgb = [int(p["r"]), int(p["g"]), int(p["b"])]
    engine.settings["color"] = rgb
    if engine.mode not in ("breathe", "music"):
        engine.stop()
        bulb.set_rgb(*rgb, engine.brightness, force=True)
    return status()


@app.post("/api/white")
def white(p: dict = Body(...)):
    engine.stop()
    bulb.set_temp(p["temp"], engine.brightness)
    return status()


@app.post("/api/brightness")
def brightness(p: dict = Body(...)):
    engine.settings["brightness"] = max(10, min(100, int(p["value"])))
    if engine.mode is None:
        bulb.set_brightness(engine.brightness)
    return status()


@app.post("/api/mode")
def mode(p: dict = Body(...)):
    key = p.get("mode")
    if not key:
        engine.stop()
    else:
        try:
            engine.start(key)
        except KeyError:
            raise HTTPException(404, f"Unknown mode {key}")
    return status()


@app.post("/api/settings")
def settings(p: dict = Body(...)):
    for k, v in p.items():
        if k in engine.settings:
            engine.settings[k] = v
    return status()


@app.post("/api/discover")
def discover():
    found = Bulb.discover()
    return {"found": [{"ip": ip, "info": info} for ip, info in found.items()]}


@app.post("/api/bulbs")
def set_bulbs(p: dict = Body(...)):
    ips = [ip.strip() for ip in p.get("ips", []) if ip.strip()]
    bulb.ips = ips
    cfg["bulbs"] = ips
    save_config(cfg)
    res = bulb.ping()
    online.clear()
    online.update({ip: r is not None for ip, r in res.items()})
    if any(online.values()):
        engine.stop()
        bulb.blink()
    return status()


if __name__ == "__main__":
    print("Bulb Studio -> http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
