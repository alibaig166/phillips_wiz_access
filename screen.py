import time

import numpy as np


def screen_sync(e, stop):
    import mss
    with mss.mss() as sct:
        mon_idx = min(int(e.settings.get("monitor", 1)), len(sct.monitors) - 1)
        mon = sct.monitors[mon_idx]
        cur = None
        cur_dim = None
        while not stop.is_set():
            t = time.time()
            img = np.asarray(sct.grab(mon))[::12, ::12, :3][..., ::-1].reshape(-1, 3).astype(np.float32)
            mx = img.max(axis=1)
            mn = img.min(axis=1)
            sat = (mx - mn) / (mx + 1)
            w = (sat ** 2 + 0.03) * (mx / 255) ** 1.5 + 1e-6
            color = (img * w[:, None]).sum(axis=0) / w.sum()
            m = color.max()
            color = color / m * 255 if m > 0 else np.array([255, 255, 255], dtype=np.float32)
            lum = float((mx / 255).mean())
            dim = 10 + (e.brightness - 10) * min(1.0, lum * 1.6) ** 0.8
            a = 0.25 + 0.5 * e.settings.get("screen_react", 0.5)
            cur = color if cur is None else cur + (color - cur) * a
            cur_dim = dim if cur_dim is None else cur_dim + (dim - cur_dim) * a
            e.bulb.set_rgb(*cur, cur_dim)
            e.info["screen_rgb"] = [int(c) for c in cur]
            stop.wait(max(0.0, 0.1 - (time.time() - t)))
