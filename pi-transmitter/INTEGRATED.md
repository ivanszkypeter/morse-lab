# Integrated Raspberry Pi Morse Lab

The Pi serves the original decoder, sender dialog, 3D viewer and same-origin GPIO API from a single Docker container. The existing NAS deployment stays available during migration. Do not run the previous headless transmitter concurrently on the same GPIO.

From the repository root, set PI_BIND_IP to the Pi's verified LAN address, GPIO_DEVICE to its header GPIO chip (default /dev/gpiochip0), and MORSE_TOKEN to a strong random value of at least 24 characters in a local environment or Portainer secret configuration. Never commit the token.

    docker compose -f compose.pi.yaml up -d --build
    docker compose -f compose.pi.yaml ps

Use HTTPS via the NAS reverse proxy before entering the token in the browser or using the microphone remotely. The token is entered in the sender dialog and is not persisted by the application. Do not expose port 8080 to the Internet; restrict it to trusted LAN clients and the proxy. The health endpoint is public but only exposes readiness. The send/stop API requires a bearer token. No CORS is enabled.

GPIO17 (physical pin 11) is active high. Use a suitable isolated interface to the Boffin circuit and verify GPIO numbering and electrical compatibility before connecting. For physical keyboard entry, focus the sender text area in a browser on the Pi; enable live mode for character-by-character sending. Paste and mobile IME input can be sent with the Send button. The previous headless keyboard component is retained as an alternative.

Tests: `cd pi-transmitter && python3 -m unittest test_web_server test_transmitter`. Existing decoder tests: `node tests/auto.test.js`.

Cutover: verify the Pi container, HTTPS via the proxy, sender authorization, microphone and physical GPIO using a safe test load. Then change the NAS reverse proxy upstream to the Pi and retire the NAS copy deployment workflow. Do not switch upstream until verification succeeds.
