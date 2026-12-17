"""Single-origin web server and bounded GPIO Morse transmitter for the Raspberry Pi.

One process serves the decoder page and the authenticated GPIO API. All GPIO writes
happen on one worker thread, so concurrent HTTP requests can never interleave pulses.
"""
import collections
import hmac
import itertools
import json
import os
import re
import signal
import sys
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from transmitter import CODES, pulses

ROOT = Path(os.getenv("WEB_ROOT", "/app/web"))
ASSETS = {"/": "index.html", "/index.html": "index.html", "/manifest.json": "manifest.json", "/viewer.html": "viewer.html"}
ASSETS.update({"/" + name: name for name in ("icon-180.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png")})
MIN_UNIT_MS, MAX_UNIT_MS, MAX_MESSAGE = 50, 500, 120


def normalize(message):
    """Upper-case, strip Hungarian accents, keep only characters with a Morse code."""
    text = unicodedata.normalize("NFD", message.upper())
    text = "".join(c for c in text if c in CODES or c == " ")
    return re.sub(" {2,}", " ", text)


class QueueFull(Exception):
    pass


class Engine:
    """Runs queued messages one at a time; the output is always LOW when idle."""

    def __init__(self, write, max_jobs=64, clock=time.monotonic):
        self.write = write
        self.max_jobs = max_jobs
        self.clock = clock
        self.cond = threading.Condition()
        self.jobs = collections.deque()
        self.current = None
        self.level = 0
        self.ids = itertools.count(1)
        self.closed = threading.Event()
        self.failed = threading.Event()
        self.thread = threading.Thread(target=self.run, name="morse-worker")
        self.thread.start()

    def submit(self, message, unit):
        with self.cond:
            if self.closed.is_set() or self.failed.is_set():
                raise RuntimeError("GPIO unavailable")
            if len(self.jobs) >= self.max_jobs:
                raise QueueFull()
            job = {"id": next(self.ids), "text": message, "unit": unit, "index": 0, "cancel": threading.Event()}
            self.jobs.append(job)
            self.cond.notify()
            return job["id"], len(self.jobs)

    def stop(self):
        """Cancel the running message and drop everything queued."""
        with self.cond:
            self.jobs.clear()
            if self.current is not None:
                self.current["cancel"].set()
            self.cond.notify_all()

    def set_speed(self, unit):
        """Use the new dot length for the remaining characters and queued jobs."""
        with self.cond:
            if self.closed.is_set() or self.failed.is_set():
                raise RuntimeError("GPIO unavailable")
            if self.current is not None:
                self.current["unit"] = unit
            for job in self.jobs:
                job["unit"] = unit

    def close(self):
        self.closed.set()
        self.stop()
        self.thread.join()

    def status(self):
        with self.cond:
            current = self.current
            return {
                "ready": not self.failed.is_set() and not self.closed.is_set(),
                "state": "sending" if current else "idle",
                "level": self.level,
                "current": None if current is None else {
                    "id": current["id"], "text": current["text"], "index": current["index"], "total": len(current["text"]), "unit_ms": round(current["unit"] * 1000)},
                "queue": [{"id": j["id"], "text": j["text"]} for j in self.jobs],
            }

    def set_level(self, level):
        self.write(level)
        self.level = level

    def play(self, job):
        deadline = self.clock()
        for index, char in enumerate(job["text"]):
            with self.cond:
                job["index"] = index
                unit = job["unit"]
            for level, units in pulses(char):
                if job["cancel"].is_set():
                    return
                self.set_level(level)
                deadline += units * unit
                if job["cancel"].wait(max(0.0, deadline - self.clock())):
                    return
        job["index"] = len(job["text"])

    def run(self):
        try:
            while True:
                with self.cond:
                    while not self.jobs and not self.closed.is_set():
                        self.cond.wait()
                    if self.closed.is_set():
                        return
                    job = self.jobs.popleft()
                    self.current = job
                try:
                    self.play(job)
                finally:
                    self.set_level(0)
                    with self.cond:
                        self.current = None
        except Exception as error:
            self.failed.set()
            with self.cond:
                self.jobs.clear()
            print("GPIO worker failed:", type(error).__name__, file=sys.stderr, flush=True)
            raise
        finally:
            try:
                self.write(0)
            except Exception:
                pass


def handler(engine, token, backend="gpio", info=None):
    expected = token.strip().upper().encode()
    info = info or {}
    failures = collections.defaultdict(collections.deque)
    failures_lock = threading.Lock()
    failure_limit, failure_window = 10, 60.0

    class Handler(BaseHTTPRequestHandler):
        server_version = "morse"
        sys_version = ""

        def log_message(self, fmt, *args):
            pass

        def reply(self, status, value):
            data = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def authorized(self):
            header = self.headers.get("Authorization", "")
            scheme, _, supplied = header.partition(" ")
            supplied = supplied.strip().upper() if scheme.lower() == "bearer" else ""
            peer = self.client_address[0]
            now = time.monotonic()
            with failures_lock:
                attempts = failures[peer]
                while attempts and now - attempts[0] >= failure_window:
                    attempts.popleft()
                blocked = len(attempts) >= failure_limit
            if blocked:
                self.reply(429, {"error": "Túl sok hibás próbálkozás; várj egy percet."})
                return False
            if hmac.compare_digest(supplied.encode(), expected):
                with failures_lock:
                    failures.pop(peer, None)
                return True
            with failures_lock:
                failures[peer].append(now)
            time.sleep(0.3)  # slows down guessing without blocking other requests
            self.reply(401, {"error": "Hibás hozzáférési kulcs"})
            return False

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/api/morse/health":
                return self.reply(200, {"ready": engine.status()["ready"]})
            if path == "/api/morse/status":
                if not self.authorized():
                    return
                return self.reply(200, dict(engine.status(), backend=backend, **info))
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
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if not self.authorized():
                return
            if self.path not in ("/api/morse/send", "/api/morse/stop", "/api/morse/speed"):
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
                changing_speed = self.path.endswith("/speed")
                unit = data.get("unit_ms") if changing_speed else data.get("unit_ms", 150)
                if type(unit) is not int or not MIN_UNIT_MS <= unit <= MAX_UNIT_MS:
                    raise ValueError()
                if changing_speed:
                    engine.set_speed(unit / 1000)
                    return self.reply(200, {"unit_ms": unit})
                message = data.get("message")
                if not isinstance(message, str) or len(message) > MAX_MESSAGE:
                    raise ValueError()
                message = normalize(message)
                if not message:
                    raise ValueError()
                job_id, pending = engine.submit(message, unit / 1000)
                return self.reply(202, {"id": job_id, "pending": pending, "text": message})
            except (ValueError, UnicodeError):
                return self.reply(400, {"error": "Érvénytelen üzenet vagy sebesség"})
            except QueueFull:
                return self.reply(429, {"error": "Az adási sor megtelt"})
            except RuntimeError:
                return self.reply(503, {"error": "GPIO nem elérhető"})
    return Handler


def make_server(engine, token, host="0.0.0.0", port=8080, backend="gpio", info=None):
    server = ThreadingHTTPServer((host, port), handler(engine, token, backend, info))
    server.daemon_threads = True
    return server


def open_gpio(chip, pin):
    """Claim one active-low output (libgpiod v2); logical ON drives the pin LOW."""
    import gpiod
    from gpiod.line import Direction, Value
    path = chip if chip.startswith("/") else "/dev/" + chip
    request = gpiod.request_lines(path, consumer="morse", config={
        pin: gpiod.LineSettings(direction=Direction.OUTPUT, active_low=True,
                                output_value=Value.INACTIVE)})

    def write(level):
        request.set_value(pin, Value.ACTIVE if level else Value.INACTIVE)

    def close():
        try:
            write(0)
        finally:
            request.release()
    return write, close


def read_token():
    token = os.environ.get("MORSE_TOKEN")
    if not token and os.environ.get("MORSE_TOKEN_FILE"):
        token = Path(os.environ["MORSE_TOKEN_FILE"]).read_text().strip()
    token = token.strip().upper() if token else ""
    if not re.fullmatch(r"[A-Z0-9]{5}", token):
        raise SystemExit("MORSE_TOKEN (or MORSE_TOKEN_FILE) must hold exactly 5 letters or digits")
    return token


def main():
    token = read_token()
    pin = int(os.getenv("GPIO_PIN", "17"))
    chip = os.getenv("GPIO_CHIP", "gpiochip0")
    if not 2 <= pin <= 27:
        raise SystemExit("GPIO_PIN must be a BCM header pin (2-27)")
    backend = os.getenv("GPIO_BACKEND", "gpio")
    if backend == "mock":  # development only: no hardware, levels are logged
        print("GPIO_BACKEND=mock: no hardware output", file=sys.stderr, flush=True)
        write, close = (lambda level: print("level", level, flush=True)), (lambda: None)
    else:
        write, close = open_gpio(chip, pin)
    engine = Engine(write)
    server = make_server(engine, token, os.getenv("BIND_HOST", "0.0.0.0"), int(os.getenv("PORT", "8080")), backend,
                         {"pin": pin, "chip": chip})
    stop = threading.Event()

    def halt(*_):
        stop.set()
    signal.signal(signal.SIGTERM, halt)
    signal.signal(signal.SIGINT, halt)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("Morse server ready: GPIO%d on %s (%s)" % (pin, chip, backend), flush=True)
    try:
        while not stop.is_set() and not engine.failed.is_set():
            stop.wait(0.25)
    finally:
        server.shutdown()
        server.server_close()
        engine.close()
        close()
    sys.exit(1 if engine.failed.is_set() else 0)


if __name__ == "__main__":
    main()
