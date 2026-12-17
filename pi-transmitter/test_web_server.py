import http.client
import json
import threading
import time
import unittest

import web_server
from web_server import Engine, QueueFull, make_server, normalize
from transmitter import pulses

TOKEN = "T3ST9"
UNIT = 0.04


class Recorder:
    """Fake GPIO line: records (monotonic time, level, thread id)."""

    def __init__(self):
        self.events = []
        self.lock = threading.Lock()

    def __call__(self, level):
        with self.lock:
            self.events.append((time.monotonic(), level, threading.get_ident()))

    def levels(self):
        with self.lock:
            return [e[1] for e in self.events]


def wait_for(predicate, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.005)
    return False


class NormalizeTest(unittest.TestCase):
    def test_hungarian_accents(self):
        self.assertEqual(normalize("Árvíztűrő tükörfúrógép"), "ARVIZTURO TUKORFUROGEP")
        self.assertEqual(normalize("ÖÜÓŐÚŰÉÁÍ"), "OUOOUUEAI")

    def test_drops_unknown_and_collapses_spaces(self):
        self.assertEqual(normalize("a  b c ☃"), "A B C ")
        self.assertEqual(normalize("SOS?"), "SOS?")
        self.assertEqual(normalize("☃"), "")


class TimingTest(unittest.TestCase):
    def test_sos_pulses(self):
        self.assertEqual(pulses("S"), [(1, 1), (0, 1), (1, 1), (0, 1), (1, 1), (0, 3)])
        self.assertEqual(pulses("O")[0], (1, 3))
        self.assertEqual(pulses(" "), [(0, 4)])

    def test_real_durations_follow_standard_timing(self):
        rec = Recorder()
        engine = Engine(rec)
        try:
            engine.submit("A E", UNIT)  # .- + gap + E: 7-unit word gap between A and E
            self.assertTrue(wait_for(lambda: engine.status()["state"] == "idle" and len(rec.events) >= 8))
        finally:
            engine.close()
        ev = rec.events
        self.assertEqual([e[1] for e in ev][:8], [1, 0, 1, 0, 0, 1, 0, 0])
        units = [(ev[i + 1][0] - ev[i][0]) / UNIT for i in range(len(ev) - 1)]
        tol = 0.45  # units; CI machines are noisy
        self.assertAlmostEqual(units[0], 1, delta=tol)         # dot
        self.assertAlmostEqual(units[1], 1, delta=tol)         # symbol gap
        self.assertAlmostEqual(units[2], 3, delta=tol)         # dash
        self.assertAlmostEqual(ev[5][0] - ev[3][0], 7 * UNIT, delta=tol * 2 * UNIT)  # 3 char gap + 4 space = 7 word gap
        self.assertAlmostEqual(units[5], 1, delta=tol)         # E
        self.assertEqual(ev[-1][1], 0)

    def test_output_is_low_when_idle(self):
        rec = Recorder()
        engine = Engine(rec)
        engine.submit("E", UNIT)
        self.assertTrue(wait_for(lambda: engine.status()["state"] == "idle" and rec.levels()[-1:] == [0] and 1 in rec.levels()))
        engine.close()
        self.assertEqual(rec.levels()[-1], 0)


class CancellationTest(unittest.TestCase):
    def test_stop_drops_queue_and_returns_low_quickly(self):
        rec = Recorder()
        engine = Engine(rec)
        try:
            engine.submit("O", 0.5)  # 1.5 s dash
            engine.submit("S", 0.5)
            self.assertTrue(wait_for(lambda: engine.status()["level"] == 1))
            started = time.monotonic()
            engine.stop()
            self.assertTrue(wait_for(lambda: engine.status()["state"] == "idle", 1.0))
            self.assertLess(time.monotonic() - started, 0.5)
            self.assertEqual(engine.status()["queue"], [])
            self.assertEqual(rec.levels()[-1], 0)
            self.assertEqual(engine.status()["level"], 0)
        finally:
            engine.close()

    def test_new_message_after_stop_is_sent(self):
        rec = Recorder()
        engine = Engine(rec)
        try:
            engine.submit("O", 0.5)
            self.assertTrue(wait_for(lambda: engine.status()["level"] == 1))
            engine.stop()
            self.assertTrue(wait_for(lambda: engine.status()["state"] == "idle", 1.0))
            before = len(rec.events)
            engine.submit("E", UNIT)
            self.assertTrue(wait_for(lambda: len(rec.events) >= before + 2))
            self.assertIn(1, rec.levels()[before:])
        finally:
            engine.close()

    def test_close_forces_low_and_stops_worker(self):
        rec = Recorder()
        engine = Engine(rec)
        engine.submit("O", 0.5)
        self.assertTrue(wait_for(lambda: engine.status()["level"] == 1))
        engine.close()
        self.assertEqual(rec.levels()[-1], 0)
        self.assertFalse(engine.thread.is_alive())


class QueueTest(unittest.TestCase):
    def test_messages_play_in_order_without_overlap(self):
        rec = Recorder()
        engine = Engine(rec)
        try:
            ids = [engine.submit(c, 0.02)[0] for c in "ETIM"]
            self.assertEqual(ids, sorted(ids))
            self.assertTrue(wait_for(lambda: engine.status()["state"] == "idle" and not engine.status()["queue"] and len(rec.events) > 12))
        finally:
            engine.close()
        self.assertEqual(len({e[2] for e in rec.events}), 1, "only the worker thread may touch the line")
        highs = []
        previous = None
        for t, level, _ in rec.events:
            if previous is not None and previous[1] == 1:
                highs.append(round((t - previous[0]) / 0.02))
            previous = (t, level)
        self.assertEqual(highs, [1, 3, 1, 1, 3, 3])  # E, T, I(..), M(--)... first pulses: E=1, T=3, I=1,1, M=3,3

    def test_concurrent_submitters_never_interleave(self):
        rec = Recorder()
        engine = Engine(rec, max_jobs=200)
        try:
            threads = [threading.Thread(target=lambda: [engine.submit("E", 0.01) for _ in range(5)]) for _ in range(8)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertTrue(wait_for(lambda: engine.status()["state"] == "idle" and not engine.status()["queue"], 10))
        finally:
            engine.close()
        levels = rec.levels()
        self.assertEqual(levels.count(1), 40)
        self.assertNotIn((1, 1), list(zip(levels, levels[1:])), "two HIGH writes in a row would mean overlapping pulses")
        self.assertEqual(len({e[2] for e in rec.events}), 1)

    def test_queue_limit(self):
        engine = Engine(lambda level: None, max_jobs=2)
        try:
            engine.submit("O", 0.5)
            self.assertTrue(wait_for(lambda: engine.status()["state"] == "sending"))
            engine.submit("E", 0.5)
            engine.submit("E", 0.5)
            with self.assertRaises(QueueFull):
                engine.submit("E", 0.5)
        finally:
            engine.close()

    def test_status_reports_current_and_queue(self):
        engine = Engine(lambda level: None)
        try:
            engine.submit("SOS", 0.2)
            engine.submit("E", 0.2)
            self.assertTrue(wait_for(lambda: engine.status()["state"] == "sending"))
            status = engine.status()
            self.assertEqual(status["current"]["text"], "SOS")
            self.assertEqual(status["current"]["total"], 3)
            self.assertEqual([j["text"] for j in status["queue"]], ["E"])
        finally:
            engine.close()


class FailureTest(unittest.TestCase):
    def test_write_error_marks_engine_failed_and_rejects_jobs(self):
        calls = []

        def write(level):
            calls.append(level)
            if len(calls) == 1:
                raise OSError("boom")
        engine = Engine(write)
        engine.submit("E", UNIT)
        try:
            self.assertTrue(wait_for(engine.failed.is_set))
            self.assertFalse(engine.status()["ready"])
            with self.assertRaises(RuntimeError):
                engine.submit("E", UNIT)
        finally:
            engine.closed.set()
            engine.thread.join(2)
        self.assertEqual(calls[-1], 0)


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = Recorder()
        cls.engine = Engine(cls.rec, max_jobs=3)
        cls.server = make_server(cls.engine, TOKEN, "127.0.0.1", 0, "mock", {"pin": 17, "chip": "gpiochip0"})
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.engine.close()

    def setUp(self):
        self.engine.stop()
        wait_for(lambda: self.engine.status()["state"] == "idle", 2)

    def call(self, method, path, body=None, token=TOKEN, ctype="application/json"):
        headers = {}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            headers["Content-Type"] = ctype
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path, data, headers)
        response = conn.getresponse()
        payload = response.read()
        conn.close()
        try:
            return response.status, json.loads(payload)
        except ValueError:
            return response.status, payload

    def test_health_is_public_and_minimal(self):
        status, body = self.call("GET", "/api/morse/health", token=None)
        self.assertEqual((status, body), (200, {"ready": True}))

    def test_status_requires_token(self):
        self.assertEqual(self.call("GET", "/api/morse/status", token=None)[0], 401)
        self.assertEqual(self.call("GET", "/api/morse/status", token="WRONG")[0], 401)
        status, body = self.call("GET", "/api/morse/status")
        self.assertEqual(status, 200)
        self.assertEqual((body["pin"], body["chip"], body["backend"]), (17, "gpiochip0", "mock"))

    def test_access_key_is_case_insensitive(self):
        status, _ = self.call("GET", "/api/morse/status", token=TOKEN.lower())
        self.assertEqual(status, 200)

    def test_post_requires_token(self):
        for path in ("/api/morse/send", "/api/morse/stop", "/api/morse/speed", "/api/morse/other"):
            self.assertEqual(self.call("POST", path, {"message": "E"}, token=None)[0], 401, path)
            self.assertEqual(self.call("POST", path, {"message": "E"}, token="wrong")[0], 401, path)

    def test_send_accepts_and_normalizes(self):
        status, body = self.call("POST", "/api/morse/send", {"message": "Őrült", "unit_ms": 500})
        self.assertEqual(status, 202)
        self.assertEqual(body["text"], "ORULT")
        self.assertIn("id", body)

    def test_validation(self):
        for body in ({"message": ""}, {"message": "☃"}, {"message": "E" * 121}, {"message": "E", "unit_ms": 49},
                     {"message": "E", "unit_ms": 501}, {"message": "E", "unit_ms": "150"}, {"message": "E", "unit_ms": True},
                     {"message": 5}, []):
            self.assertEqual(self.call("POST", "/api/morse/send", body)[0], 400, body)
        self.assertEqual(self.call("POST", "/api/morse/send", b"not json")[0], 400)
        self.assertEqual(self.call("POST", "/api/morse/send", b'{"message":"E"}', ctype="text/plain")[0], 400)

    def test_queue_full_returns_429(self):
        self.call("POST", "/api/morse/send", {"message": "O", "unit_ms": 500})
        wait_for(lambda: self.engine.status()["state"] == "sending")
        codes = [self.call("POST", "/api/morse/send", {"message": "E", "unit_ms": 500})[0] for _ in range(4)]
        self.assertEqual(codes, [202, 202, 202, 429])

    def test_stop_cancels_current_and_queue(self):
        self.call("POST", "/api/morse/send", {"message": "O", "unit_ms": 500})
        self.call("POST", "/api/morse/send", {"message": "S", "unit_ms": 500})
        wait_for(lambda: self.engine.status()["level"] == 1)
        self.assertEqual(self.call("POST", "/api/morse/stop", {})[0], 200)
        self.assertTrue(wait_for(lambda: self.engine.status()["state"] == "idle", 1.5))
        _, body = self.call("GET", "/api/morse/status")
        self.assertEqual((body["state"], body["queue"], body["level"]), ("idle", [], 0))

    def test_speed_change_updates_remaining_characters_and_queued_messages(self):
        start = len(self.rec.events)
        self.assertEqual(self.call("POST", "/api/morse/send", {"message": "AE", "unit_ms": 200})[0], 202)
        self.assertEqual(self.call("POST", "/api/morse/send", {"message": "E", "unit_ms": 500})[0], 202)
        self.assertTrue(wait_for(lambda: self.engine.status()["level"] == 1))
        status, body = self.call("POST", "/api/morse/speed", {"unit_ms": 75})
        self.assertEqual((status, body), (200, {"unit_ms": 75}))
        self.assertEqual(self.call("GET", "/api/morse/status")[1]["current"]["unit_ms"], 75)
        self.assertTrue(wait_for(lambda: self.engine.status()["state"] == "idle"))
        events = self.rec.events[start:]
        marks = [end[0] - begin[0] for begin, end in zip(events, events[1:]) if begin[1] == 1]
        self.assertEqual(len(marks), 4)
        for actual, expected in zip(marks, [0.2, 0.6, 0.075, 0.075]):
            self.assertAlmostEqual(actual, expected, delta=0.045)

    def test_speed_requires_valid_dot_length(self):
        for body in ({}, {"unit_ms": 49}, {"unit_ms": 501}, {"unit_ms": "150"}, {"unit_ms": True}):
            self.assertEqual(self.call("POST", "/api/morse/speed", body)[0], 400, body)

    def test_static_and_unknown_paths(self):
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertEqual(self.call("GET", "/../etc/passwd")[0], 404)
        self.assertEqual(self.call("GET", "/api/morse/send")[0], 404)



class UiParityTest(unittest.TestCase):
    def test_browser_table_matches_server_codes(self):
        import re
        from pathlib import Path
        from transmitter import CODES
        html = (Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")
        match = re.search(r'const table="((?:[^"\\]|\\.)*)"\.split\(" "\)', html)
        self.assertIsNotNone(match, "transmit table not found in index.html")
        items = match.group(1).replace('\\"', '"').split(" ")
        self.assertEqual(dict(zip(items[0::2], items[1::2])), CODES)


class TokenConfigTest(unittest.TestCase):
    def test_read_token_requires_five_alphanumeric_characters(self):
        from unittest.mock import patch
        for value in ("ABCDE", "abcde", "A2B3C"):
            with self.subTest(value=value), patch.dict("os.environ", {"MORSE_TOKEN": value}, clear=True):
                self.assertEqual(web_server.read_token(), value.upper())
        for value in ("", "ABCDE1", "AB!DE", "1234"):
            with self.subTest(value=value), patch.dict("os.environ", {"MORSE_TOKEN": value}, clear=True):
                with self.assertRaises(SystemExit):
                    web_server.read_token()


class GpioPolarityTest(unittest.TestCase):
    def test_idle_is_physical_high_and_sound_is_physical_low(self):
        import sys
        import types
        from unittest.mock import patch

        line_module = types.ModuleType("gpiod.line")
        line_module.Direction = types.SimpleNamespace(OUTPUT="output")
        line_module.Value = types.SimpleNamespace(ACTIVE="active", INACTIVE="inactive")
        fake = types.ModuleType("gpiod")
        fake.__path__ = []
        calls = {}

        class FakeRequest:
            def set_value(self, pin, value):
                calls.setdefault("values", []).append((pin, value))
            def release(self):
                calls["released"] = True

        def line_settings(**kwargs):
            calls["settings"] = kwargs
            return kwargs

        def request_lines(path, consumer, config):
            calls.update(path=path, consumer=consumer, config=config)
            return FakeRequest()

        fake.LineSettings = line_settings
        fake.request_lines = request_lines
        with patch.dict(sys.modules, {"gpiod": fake, "gpiod.line": line_module}):
            write, close = web_server.open_gpio("gpiochip0", 17)
            write(1)  # Morse mark: logical ON, physical LOW because active_low=True.
            write(0)  # Idle: logical OFF, physical HIGH.
            close()
        settings = calls["config"][17]
        self.assertTrue(settings["active_low"])
        self.assertEqual(settings["output_value"], "inactive")
        self.assertEqual(calls["values"], [(17, "active"), (17, "inactive"), (17, "inactive")])
        self.assertTrue(calls["released"])


if __name__ == "__main__":
    unittest.main()
