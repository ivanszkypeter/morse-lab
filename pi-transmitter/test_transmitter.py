import unittest
from transmitter import gpio_level, pulses, CODES

class MorseTest(unittest.TestCase):
    def test_alphabet(self):
        self.assertEqual(len(CODES), 54)
        self.assertTrue(set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") <= set(CODES))
    def test_sos(self):
        self.assertEqual([d for l,d in pulses('S') if l], [1,1,1])
        self.assertEqual([d for l,d in pulses('O') if l], [3,3,3])
    def test_spacing(self):
        self.assertEqual(pulses('A'), [(1,1),(0,1),(1,3),(0,3)])
        self.assertEqual(pulses(' '), [(0,4)])
    def test_active_low_gpio(self):
        self.assertEqual(gpio_level(1), 0)  # sound: physical LOW
        self.assertEqual(gpio_level(0), 1)  # idle: physical HIGH

if __name__ == '__main__':
    unittest.main()
