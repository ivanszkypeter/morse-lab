import os
import queue
import threading
import time
import signal

CODES = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", """
.- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --..
----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.
""".split()))

# ITU punctuation, identical to the decoder table in index.html.
CODES.update({".": ".-.-.-", ",": "--..--", "?": "..--..", "/": "-..-.", "-": "-....-", "'": ".----.",
              "!": "-.-.--", "(": "-.--.", ")": "-.--.-", "&": ".-...", ":": "---...", ";": "-.-.-.",
              "=": "-...-", "+": ".-.-.", "_": "..--.-", '"': ".-..-.", "$": "...-..-", "@": ".--.-."})

def pulses(char):
    if char == " ":
        return [(0, 4)]
    result = []
    for i, symbol in enumerate(CODES.get(char, "")):
        if i:
            result.append((0, 1))
        result.append((1, 1 if symbol == "." else 3))
    if result:
        result.append((0, 3))
    return result

def gpio_level(level):
    """Map logical sound state to the active-low Q1 switch's physical level."""
    return 0 if level else 1

def main():
    import evdev
    import lgpio
    pin = int(os.getenv("GPIO_PIN", "17"))
    unit = int(os.getenv("MORSE_UNIT_MS", "150")) / 1000
    if not 0.02 <= unit <= 2:
        raise ValueError("MORSE_UNIT_MS must be between 20 and 2000")
    pending = queue.Queue(maxsize=256)
    stop = threading.Event()
    def shutdown(*_):
        stop.set()
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    chip = lgpio.gpiochip_open(0)
    try:
        lgpio.gpio_claim_output(chip, pin, gpio_level(0))
        def send():
            try:
                while not stop.is_set():
                    try:
                        char = pending.get(timeout=0.2)
                    except queue.Empty:
                        continue
                    for level, duration in pulses(char):
                        lgpio.gpio_write(chip, pin, gpio_level(level))
                        if stop.wait(duration * unit):
                            break
            finally:
                stop.set()
                lgpio.gpio_write(chip, pin, gpio_level(0))
        worker = threading.Thread(target=send)
        worker.start()
        try:
            import select
            with evdev.InputDevice("/dev/input/morse-keyboard") as keyboard:
                print("Morse transmitter ready")
                while not stop.is_set():
                    if not select.select([keyboard.fd], [], [], 0.2)[0]:
                        continue
                    for event in keyboard.read():
                        if event.type != evdev.ecodes.EV_KEY or event.value != 1:
                            continue
                        key = evdev.ecodes.KEY.get(event.code, "")
                        if not isinstance(key, str):
                            continue
                        char = " " if key == "KEY_SPACE" else key.removeprefix("KEY_")
                        if char not in CODES and char != " ":
                            continue
                        try:
                            pending.put_nowait(char)
                        except queue.Full:
                            print("Transmit queue full; character dropped")
        finally:
            stop.set()
            worker.join()
    finally:
        lgpio.gpiochip_close(chip)

if __name__ == "__main__":
    main()
