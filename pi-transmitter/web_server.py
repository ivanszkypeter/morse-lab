"""Single-origin web server and bounded GPIO Morse transmitter."""
import hmac
import json
import os
import queue
import signal
import threading
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from transmitter import pulses, CODES

ROOT = Path(os.getenv("WEB_ROOT", "/app/web"))
ASSETS = {"/": "index.html", "/index.html": "index.html", "/manifest.json": "manifest.json", "/viewer.html": "viewer.html"}
ASSETS.update({"/" + name: name for name in ("icon-180.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png")})

def normalize(message):
    text = unicodedata.normalize("NFD", message.upper())
    return "".join(c for c in text if c in CODES or c == " ")

class Engine:
    def __init__(self, write):
        self.write = write
        self.jobs = queue.Queue(32)
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.closed = threading.Event()
        self.failed = threading.Event()
        self.thread = threading.Thread(target=self.run)
        self.thread.start()

    def submit(self, message, unit):
        with self.lock:
            if self.closed.is_set() or self.failed.is_set():
                raise RuntimeError("GPIO unavailable")
            self.jobs.put_nowait((message, unit))
            return self.jobs.qsize()

    def stop(self):
        with self.lock:
            self.cancel.set()
            while True:
                try:
                    self.jobs.get_nowait()
                except queue.Empty:
                    break

    def close(self):
        self.closed.set()
        self.stop()
        self.thread.join()

    def run(self):
        try:
            while not self.closed.is_set():
                with self.lock:
                    try:
                        message, unit = self.jobs.get_nowait()
                    except queue.Empty:
                        message = None
                    if message is not None:
                        self.cancel.clear()
                if message is None:
                    self.closed.wait(0.02)
                    continue
                try:
                    for char in message:
                        if self.cancel.is_set():
                            break
                        for level, units in pulses(char):
                            if self.cancel.is_set():
                                break
                            self.write(level)
                            if self.cancel.wait(units * unit):
                                break
                finally:
                    self.write(0)
        except Exception:
            self.failed.set()
            raise
        finally:
            self.write(0)

def handler(engine, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def reply(self, status, value):
            data = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/api/morse/health":
                return self.reply(200, {"ready": not engine.failed.is_set() and not engine.closed.is_set()})
            if path not in ASSETS:
                return self.reply(404, {"error": "Not found"})
            file = ROOT / ASSETS[path]
            if not file.is_file():
                return self.reply(404, {"error": "Not found"})
            data = file.read_bytes()
            types = {".html": "text/html; charset=utf-8", ".json": "application/manifest+json", ".png": "image/png"}
            self.send_response(200)
            self.send_header("Content-Type", types[file.suffix])
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), ("Bearer " + token).encode()):
                return self.reply(401, {"error": "Hibás hozzáférési kulcs"})
            if self.path not in ("/api/morse/send", "/api/morse/stop"):
                return self.reply(404, {"error": "Not found"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096 or self.headers.get_content_type() != "application/json":
                    raise ValueError()
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError()
                if self.path.endswith("/stop"):
                    engine.stop()
                    return self.reply(200, {"stopped": True})
                message = data.get("message")
                unit = data.get("unit_ms", 150)
                if not isinstance(message, str) or len(message) > 120 or type(unit) is not int or not 50 <= unit <= 500:
                    raise ValueError()
                message = normalize(message)
                if not message or len(message) > 120:
                    raise ValueError()
                pending = engine.submit(message, unit / 1000)
                return self.reply(202, {"pending": pending})
            except (ValueError, UnicodeError):
                return self.reply(400, {"error": "Érvénytelen üzenet vagy sebesség"})
            except queue.Full:
                return self.reply(429, {"error": "Az adási sor megtelt"})
            except RuntimeError:
                return self.reply(503, {"error": "GPIO nem elérhető"})
    return Handler

def main():
    import gpiod
    token = os.environ["MORSE_TOKEN"]
    if len(token) < 24:
        raise ValueError("MORSE_TOKEN must be at least 24 characters")
    chip = gpiod.Chip("/dev/gpiochip0")
    line = chip.get_line(int(os.getenv("GPIO_PIN", "17")))
    line.request(consumer="morse", type=gpiod.LINE_REQ_DIR_OUT, default_vals=[0])
    engine = Engine(line.set_value)
    server = ThreadingHTTPServer(("0.0.0.0", 8080), handler(engine, token))
    server.timeout = 0.25
    server.daemon_threads = True
    shutdown = threading.Event()
    def halt(*_):
        shutdown.set()
    signal.signal(signal.SIGTERM, halt)
    signal.signal(signal.SIGINT, halt)
    try:
        while not shutdown.is_set() and not engine.failed.is_set():
            server.handle_request()
    finally:
        server.server_close()
        engine.close()
        line.release()
        chip.close()

if __name__ == "__main__":
    main()
