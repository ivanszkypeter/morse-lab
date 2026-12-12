# Raspberry Pi Morse transmitter (optional headless keyboard sender)

The integrated web transmitter (see the main README) is the primary way to send. This older headless variant is an alternative that reads a dedicated keyboard without a browser. Do not run both on the same GPIO.

Optional companion to the integrated browser adó. A dedicated USB or Bluetooth keyboard sends A–Z, 0–9 and spaces as Morse pulses on BCM GPIO17 (physical pin 11). The existing Q1 PNP switch is active-low: logical sound ON drives GPIO17 LOW; idle drives it HIGH. R4 pulls Q1 off when the GPIO is released. Do not run this headless variant at the same time as the web service.

## Setup

On the Pi, identify the GPIO chip and dedicated keyboard using `ls /dev/gpiochip*`, `gpioinfo` (if installed), and `ls -l /dev/input/by-id/`. Set KEYBOARD_DEVICE to the actual dedicated keyboard event device (or its stable by-id symlink). Do not use a keyboard used for passwords: the transmitter receives all supported keystrokes while running.

```sh
cd pi-transmitter
export KEYBOARD_DEVICE=/dev/input/by-id/YOUR-keyboard-event-kbd
docker compose up -d --build
docker compose logs -f
```

If the Pi header GPIO controller is not gpiochip0, set GPIO_DEVICE to its actual device path. GPIO_PIN and MORSE_UNIT_MS are configurable. Default timing is 150 ms per unit; dot/dash 1/3 units, intra-letter gap 1, inter-letter gap 3, space adds 4 units. Human typing pauses can make gaps longer. Keyboard mapping uses Linux key codes (US-style physical positions); Hungarian layout and accented characters are not yet supported. Recreate the container if the keyboard disconnects and receives a new device node.

The existing web decoder and its deployment remain independent. This component is a first implementation; Docker build and real GPIO operation require verification on the Pi.
