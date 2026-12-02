import unittest
from web_server import normalize, Engine
from transmitter import pulses
import time

class WebTransmitterTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize("Árvíz 123!"), "ARVIZ 123")
    def test_sos(self):
        self.assertEqual(pulses("S"), [(1,1),(0,1),(1,1),(0,1),(1,1),(0,3)])
    def test_cancel(self):
        levels=[]
        engine=Engine(levels.append)
        try:
            engine.submit("O", 0.1)
            deadline=time.monotonic()+2
            while 1 not in levels and time.monotonic()<deadline:
                time.sleep(0.01)
            self.assertIn(1,levels)
            engine.stop()
        finally:
            engine.close()
        self.assertEqual(levels[-1],0)

if __name__ == "__main__":
    unittest.main()
