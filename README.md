# Boffin Morse Lab

A hands-on electronics and software project combining a physical Morse code transmitter built with Boffin / Snap Circuits and a browser-based audio decoder.

**[Open the live Morse decoder](https://morse.ivanszky.hu)**

## How it works

```mermaid
flowchart LR
    A[Boffin telegraph] -->|Audio tone| B[Microphone]
    B --> C[Local audio processing]
    C --> D[Morse symbols]
    D --> E[Decoded text]
```

Press the physical telegraph button briefly to transmit a dot, or hold it longer to transmit a dash. The browser listens to the sound and converts the sequence into readable text in real time.

For example, `... --- ...` means **SOS**.

## Hardware: Boffin 500 transmitter

The existing Boffin 500 oscillator uses NPN transistor Q2 and its speaker. PNP transistor Q1 lets GPIO17 switch the oscillator electronically. The manual S2 button remains independent, and diode D3 prevents reverse feeding from the 5 V circuit.

| Component | Identifier | Function |
| --- | --- | --- |
| PNP transistor | Q1 | GPIO-controlled electronic switch |
| NPN transistor | Q2 | Existing audio oscillator |
| Diode | D3 | Prevents reverse feeding from the 5 V supply |
| Momentary push button | S2 | Manual operation remains available |
| R2, 1 kΩ | R2 | GPIO17-to-Q1 base resistor |
| R4, 10 kΩ | R4 | Pull-up to 3.3 V; keeps Q1 off while idle |

The existing physical circuit is already assembled; the software adds no parts and does not change the board wiring.

### Assembly layout

![Boffin #347 — digital assembly layout](docs/assets/assembly.svg)

Photo-based reconstruction of the physical build, with component positions and snap connections.

### Color-coded 3D reconstruction

![Color-coded Boffin #347 3D assembly with component legend](docs/assets/assembly-3d.svg)

[**Open the interactive color 3D viewer**](https://morse.ivanszky.hu/viewer.html) — rotate, zoom and highlight individual components directly in your browser. [Viewer source on GitHub](docs/assets/viewer.html).

[Monochrome STL geometry (GitHub native viewer)](docs/assets/telegraph.stl) remains available as a secondary export.

[Structured hardware data (JSON)](docs/assets/project.json) · [Assembly drawing (SVG)](docs/assets/assembly.svg)

Both representations are approximate geometric reconstructions of the photographed assembly, not dimensionally accurate scans or manufacturing models. The color viewer uses simplified geometry and an assumed grid pitch.

## Software: browser-based Morse decoder

The application processes audio locally in the browser, without sending microphone recordings to a server.

- Continuous microphone input and real-time decoding
- Audio file decoding
- Automatic tone and timing detection
- Calibration and manual settings
- Live display of Morse symbols and the current character
- Built-in SOS self-test
- Installable app without browser bars; everything fits one screen

### Automatic recognition

Automatic recognition is enabled by default.

For audio files, the application estimates the tone, transmission speed and pauses from the complete recording.

For live microphone input, the Boffin tone can be recognized from the first signal. Each beep updates the displayed Morse symbols. The character appears, and is added to the message, after a pause. Recognition can improve as the application learns the sender's rhythm. Other audio sources may take a few seconds to learn.

The decoder is designed to tolerate irregular timing, including children learning Morse code:

| Action | Suggested timing |
| --- | --- |
| Dot | Short press |
| Dash | Longer press, ideally around three dot lengths |
| Pause within a letter | Less than approximately 0.7 seconds |
| Pause between letters | Approximately 1 second |
| Pause between words | Approximately 4 seconds |

Disable automatic recognition to adjust the settings manually.

## Two modes: receive (Vétel) and transmit (Adás)

The page has two clearly separated modes, switched with the two big buttons below the title (`#vetel` and `#adas` open them directly).

**Vétel (receive)** is the decoder described above.

**Adás (transmit)** drives the Boffin telegraph circuit from the Raspberry Pi GPIO:

- Type in the message box on any computer, phone or tablet, or on a **physical keyboard connected to the Pi** (open the page in the Pi's browser; only keystrokes inside the message box are used, nothing system-wide is captured).
- **Immediate mode** sends every typed character at once; **Küldés** sends the whole message. Messages are queued and shown with the current character highlighted.
- **Leállítás** stops the transmission at once, empties the queue and returns GPIO17 HIGH (sound off).
- Speed is adjustable (dot length 50-500 ms, default 150 ms, shown as words per minute) and a live Morse preview shows what will be sent.
- If the access key is empty, the browser plays Morse locally through this device's speaker. Enter the key to transmit through the Raspberry Pi and Boffin circuit. The local mode is useful for checking the microphone receiver with a second device.
- Hungarian accents are normalized (`á`→`A`, `ő`→`O`, `ű`→`U`); characters without a Morse code are dropped. Letters, digits and ITU punctuation are supported.
- The connection panel shows whether the GPIO line is claimed (`GPIO kész`), the pin and chip, and whether it is sending.

Timing is standard: dot 1 unit, dash 3, gap between symbols 1, between letters 3 and between words 7.

## Screenshots

Phone view, taken in headless Chromium against the app with the mock GPIO backend (hence "TESZT, nincs hardver" in the status line).

| Vétel (receive), phone | Adás (transmit), phone |
|---|---|
| <img src="docs/screenshots/phone-receive.png" width="280" alt="Receive mode on phone"> | <img src="docs/screenshots/phone-transmit.png" width="280" alt="Transmit mode on phone"> |

## Architecture

```mermaid
flowchart LR
    U[Browser: phone, laptop, Pi keyboard] -->|HTTPS| CF[Cloudflare Tunnel]
    CF --> N[NAS: webhosting nginx<br/>morse.ivanszky.hu reverse proxy only]
    N -->|HTTP, LAN| P[Raspberry Pi 4: container morse :8080]
    P --> W[web_server.py: page + API + queue worker]
    W -->|libgpiod| G[GPIO17 pin 11]
    G -->|Q1 PNP active-low switch| B[Boffin 500 oscillator]
    GH[GitHub Actions] -->|tests on GitHub runner| T[test job]
    T -->|deploy job| R[Runner container on the Pi, outbound only]
    R -->|docker compose build + up| P
    PT[Portainer on the NAS] -.->|Agent :9001, environment 4| P
```

The whole application, page and GPIO API, is one container on the Raspberry Pi. The NAS only terminates the public hostname and proxies to the Pi; it hosts no copy of the page. The Pi port is bound to the Pi's LAN address and is never forwarded to the Internet.

## Hardware connection

| Wire | Raspberry Pi pin | Circuit connection |
| --- | --- |
| Wire | Raspberry Pi pin | Circuit connection |
| --- | --- | --- |
| Red | 5 V | Audio oscillator power |
| Black | GND | Common ground |
| White | 3.3 V, physical pin 1 | Q1 emitter |
| Yellow | 3.3 V | R4 10 kΩ pull-up |
| Green | BCM GPIO17, physical pin 11 | Q1 base through R2 1 kΩ |

GPIO17 uses **active-low logic**: LOW turns Q1 on and sounds the oscillator; HIGH turns it off. D3 prevents reverse feeding from the oscillator's 5 V circuit. S2 works independently. The green wire must go through R2 as shown; do not connect 5 V to a Pi GPIO pin.

The header GPIO controller on a Raspberry Pi 4 is `gpiochip0` (`pinctrl-bcm2711`, 58 lines; `gpiochip1` is the small firmware expander; on Raspberry Pi OS trixie `/dev/gpiochip4` is a compatibility symlink to `gpiochip0`). Check with `gpiodetect`.

## GPIO configuration

| Setting | Default | Meaning |
| --- | --- | --- |
| `GPIO_PIN` | `17` | BCM line offset (2-27) |
| `GPIO_CHIP` | `gpiochip0` | GPIO chip name under `/dev` |
| `GPIO_GID` | `986` | numeric group id of `gpio` on the Pi (`getent group gpio`); the container is unprivileged and gets only this group and the single device node |
| `PI_BIND_IP` | `192.168.2.167` | LAN address the port is published on |
| `GPIO_BACKEND` | `gpio` | `mock` only for development without hardware: no output, the page says so |

The container drops all capabilities, has a read-only root file system, `no-new-privileges`, memory and process limits and is not privileged. GPIO17 is initialized physically HIGH, goes LOW only for Morse marks, then returns HIGH between messages, after cancellation, on shutdown and on errors. An I/O failure marks the service not ready and the container restarts.

R4's pull-up keeps Q1 off when GPIO17 is released. The physical S2 button remains independent.

## Security

- The page and `GET /api/morse/health` (only `{"ready": true}`) are public. **`status`, `send`, `speed` and `stop` require `Authorization: Bearer <token>`**; failures are answered after a short delay.
- The five-character access key is stored only on the Pi in `/opt/rpi-infra/morse/token` (mode 0400, readable by the container user) and mounted as a Docker secret file. It is never committed, never in the image or environment. Authentication ignores letter case. The API limits failed attempts to 10 per source IP per minute. Anyone who knows the key can send and stop Morse, so keep it private. "Megjegyzés ezen az eszközön" stores it in that browser only if ticked.
- The Pi application port is published on the Pi's LAN address only and the router does not forward it. The microphone needs HTTPS, which Cloudflare provides in front of the NAS proxy; those settings are unchanged.
- Request bodies are limited (4 KiB, 120 characters, 64 queued messages); no CORS is enabled.
- Anyone holding the token can key the output. The Boffin's manual S2 button remains independent of software.

## Running and testing

Tests (no hardware needed, GPIO is mocked):

```bash
node tests/auto.test.js          # decoder regression
node tests/syntax.test.js        # inline JavaScript compiles
cd pi-transmitter && python3 -m unittest -v test_transmitter test_web_server
```

The Python tests cover the queue, cancellation, timing with a fake line, concurrent submitters, API authentication, validation and the parity of the browser and server code tables.

Local run without hardware: `GPIO_BACKEND=mock MORSE_TOKEN=MORSE WEB_ROOT=<dir with index.html> BIND_HOST=127.0.0.1 python3 pi-transmitter/web_server.py` (from `pi-transmitter/`).

## Deployment on the Raspberry Pi

One time setup on the Pi (already done on the production Pi):

```bash
sudo install -d /opt/rpi-infra/morse
# non-secret settings
printf 'PI_BIND_IP=192.168.2.167\nGPIO_PIN=17\nGPIO_CHIP=gpiochip0\nGPIO_GID=986\n' | sudo tee /opt/rpi-infra/morse/morse.env
# Five-character access key: write it privately; never print or commit it.
python3 -c 'import secrets; a="ABCDEFGHJKLMNPQRSTUVWXYZ23456789"; print("".join(secrets.choice(a) for _ in range(5)))' | sudo tee /opt/rpi-infra/morse/token >/dev/null
sudo chown 10001:10001 /opt/rpi-infra/morse/token && sudo chmod 0400 /opt/rpi-infra/morse/token
```

Manual deploy from a checkout: `docker compose -p morse --env-file /opt/rpi-infra/morse/morse.env -f compose.pi.yaml up -d --build`. Check with `docker ps` (status `healthy`), `curl http://192.168.2.167:8080/api/morse/health` and `gpioinfo -c gpiochip0 | grep GPIO17` (should show `output consumer="morse"`).

### Portainer

The Pi is Portainer environment 4 (`Raspberry Pi 4`, Agent on `192.168.2.167:9001`), so the `morse` container and its health, logs and restarts are visible in Portainer. The container is created by the deploy workflow (Docker Compose project `morse`); it can be restarted or inspected from Portainer, but change the configuration through the repository.

### Reverse proxy on the NAS

`webhosting/nginx/conf.d/morse-domain.conf` proxies `morse.ivanszky.hu` to `http://192.168.2.167:8080` and keeps the Cloudflare tunnel, HTTPS redirect and `no-cache` behaviour. The tunnel ingress itself is unchanged.

## CI/CD

[`.github/workflows/ci-deploy.yml`](.github/workflows/ci-deploy.yml):

1. **test** (GitHub-hosted runner, on every push and pull request): decoder tests, JavaScript syntax check, Python tests, Docker Compose validation and an image build.
2. **deploy** (only pushes to `main`, only after **test** passed): runs on a self-hosted runner container on the Pi (labels `rpi4`, `morse`). The runner connects out to GitHub, so the Pi accepts no inbound connection from the Internet. It builds the arm64 image on the Pi, keeps the previous image as `morse-lab:previous`, starts the new container, waits for `healthy`, then verifies the health endpoint, the served page and that unauthenticated `send` returns 401. If any step fails, the previous image is restored.

The runner is defined in `/opt/rpi-infra/github-runner-morse/compose.yaml` on the Pi (not in this repository). It mounts the Docker socket, which is equivalent to root on the Pi: keep the repository private and the deploy job restricted to `main`.

## Troubleshooting and rollback

| Symptom | Check |
| --- | --- |
| Adás shows "Hibás hozzáférési kulcs" | wrong token; read `/opt/rpi-infra/morse/token` on the Pi |
| "A Pi adó nem elérhető" | `docker ps` on the Pi, `docker logs morse`, then `curl http://192.168.2.167:8080/api/morse/health` from the NAS |
| Container restarts with a GPIO error | another process holds GPIO17 (`gpioinfo -c gpiochip0 | grep GPIO17`); wrong `GPIO_GID` or `GPIO_CHIP` |
| 502 on morse.ivanszky.hu | Pi down or container unhealthy; roll the proxy back (below) |
| Pi IP changed | update `PI_BIND_IP` in `morse.env` and the upstream in the NAS vhost |

Roll back the application: `git revert` the bad commit on `main` (the workflow redeploys), or on the Pi `docker tag morse-lab:previous morse-lab:local && docker compose -p morse --env-file /opt/rpi-infra/morse/morse.env -f compose.pi.yaml up -d --no-build --force-recreate`.

Roll back the proxy to the static NAS copy: the previous vhost is kept on the NAS as `/volume1/docker/webhosting/nginx/conf.d/morse-domain.conf.static-backup` (outside `*.conf` loading, rename to `morse-domain.conf`, reload nginx); the static files stay in `/volume1/docker/webhosting/sites/morse`.

Physical verification is not covered by software tests: measure GPIO17 (pin 11) with a multimeter or oscilloscope or an LED with resistor while sending `SOS`; the dot should last the configured unit.

## Project structure

```text
.
├── index.html                  # Decoder and transmit page
├── compose.pi.yaml             # Raspberry Pi deployment (one container)
├── pi-transmitter/
│   ├── web_server.py           # Static files, authenticated API, queue worker, libgpiod
│   ├── transmitter.py          # Morse table and timing (+ optional headless keyboard sender)
│   ├── Dockerfile.web          # arm64 image
│   └── test_*.py               # Python tests
├── docs/assets/                # Hardware drawing, STL model, 3D viewer
├── tests/                      # Decoder regression and JavaScript syntax tests
└── .github/workflows/
    └── ci-deploy.yml           # Tests, deploy to the Pi, health check, rollback
```

## Roadmap

- [x] Physical Boffin Morse transmitter
- [x] Browser-based microphone decoder
- [x] Audio file support and automatic recognition
- [x] Docker deployment on the Raspberry Pi
- [x] Transmit mode with GPIO output and queue
- [x] Include digital assembly diagram
- [x] Include GitHub-viewable 3D model and structured hardware data
- [ ] Include original build photographs
- [ ] Record an end-to-end demonstration
- [ ] Explore micro:bit and Bluetooth integration

## Credits

An independent educational project using the Boffin 500 electronics kit. Boffin is a third-party brand. This project is not affiliated with or endorsed by its manufacturer.
