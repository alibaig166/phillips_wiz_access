import json
import socket
import threading
import time

PORT = 38899


class Bulb:
    def __init__(self, ips=None):
        self.ips = list(ips or [])
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.lock = threading.Lock()
        self.min_interval = 0.05
        self._last_time = 0
        self._last_params = None
        self.state = {"on": True, "r": 255, "g": 255, "b": 255, "dimming": 100, "temp": None}

    def _send(self, payload):
        data = json.dumps(payload).encode()
        with self.lock:
            for ip in self.ips:
                try:
                    self.sock.sendto(data, (ip, PORT))
                except OSError:
                    pass

    def _pilot(self, params, force):
        now = time.time()
        if not force:
            if now - self._last_time < self.min_interval:
                return False
            if params == self._last_params and now - self._last_time < 1.0:
                return False
        self._last_time = now
        self._last_params = params
        self._send({"method": "setPilot", "params": params})
        return True

    def set_rgb(self, r, g, b, dimming=None, force=False):
        r, g, b = [max(0, min(255, int(v))) for v in (r, g, b)]
        if r == g == b == 0:
            r = g = b = 1
        dim = self.state["dimming"] if dimming is None else dimming
        dim = max(10, min(100, int(dim)))
        if self._pilot({"state": True, "r": r, "g": g, "b": b, "dimming": dim}, force):
            self.state.update(on=True, r=r, g=g, b=b, dimming=dim, temp=None)

    def set_temp(self, kelvin, dimming=None, force=True):
        k = max(2200, min(6500, int(kelvin)))
        dim = max(10, min(100, int(self.state["dimming"] if dimming is None else dimming)))
        if self._pilot({"state": True, "temp": k, "dimming": dim}, force):
            self.state.update(on=True, temp=k, dimming=dim)

    def set_brightness(self, dimming):
        if self.state["temp"]:
            self.set_temp(self.state["temp"], dimming)
        else:
            s = self.state
            self.set_rgb(s["r"], s["g"], s["b"], dimming, force=True)

    def power(self, on):
        self._last_params = None
        self._send({"method": "setState", "params": {"state": bool(on)}})
        self.state["on"] = bool(on)

    def ping(self, timeout=1.0):
        result = {}
        msg = json.dumps({"method": "getPilot", "params": {}}).encode()
        for ip in self.ips:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(timeout)
            try:
                s.sendto(msg, (ip, PORT))
                data, _ = s.recvfrom(2048)
                result[ip] = json.loads(data.decode()).get("result", {})
            except (OSError, ValueError):
                result[ip] = None
            finally:
                s.close()
        return result

    def blink(self):
        for dim in (100, 10, 100):
            self._send({"method": "setPilot", "params": {"state": True, "r": 0, "g": 255, "b": 120, "dimming": dim}})
            time.sleep(0.35)
        self._last_params = None

    @staticmethod
    def discover(timeout=2.0):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.settimeout(0.3)
        msg = json.dumps({"method": "getPilot", "params": {}}).encode()
        found = {}
        end = time.time() + timeout
        for _ in range(3):
            try:
                s.sendto(msg, ("255.255.255.255", PORT))
            except OSError:
                pass
        while time.time() < end:
            try:
                data, addr = s.recvfrom(2048)
                found[addr[0]] = json.loads(data.decode()).get("result", {})
            except (socket.timeout, ValueError):
                continue
            except OSError:
                break
        s.close()
        return found
