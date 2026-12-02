import colorsys
import math
import time


def hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def make_fade(period):
    def run(e, stop):
        t0 = time.time()
        h0 = colorsys.rgb_to_hsv(*[c / 255 for c in e.color])[0]
        while not stop.is_set():
            h = h0 + (time.time() - t0) * e.speed / period
            e.bulb.set_rgb(*hsv(h), e.brightness)
            stop.wait(0.1)
    return run


def breathe(e, stop):
    t0 = time.time()
    while not stop.is_set():
        period = 4.0 / e.speed
        x = (1 - math.cos(2 * math.pi * (time.time() - t0) / period)) / 2
        e.bulb.set_rgb(*e.color, 10 + (e.brightness - 10) * x)
        stop.wait(0.08)


def cycle(e, stop):
    i = 0
    while not stop.is_set():
        e.bulb.set_rgb(*e.palette[i % len(e.palette)], e.brightness, force=True)
        i += 1
        stop.wait(1.5 / e.speed)
