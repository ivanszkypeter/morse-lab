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

## Hardware: Boffin #347 — Telegraph

The transmitter is based on the Boffin / Elenco Snap Circuits Telegraph project #347. A transistor oscillator generates an audible tone through the speaker whenever the push button is pressed.

| Component | Identifier | Quantity |
| --- | --- | ---: |
| 100 kΩ resistor | R5 | 1 |
| 0.02 µF capacitor | C1 | 1 |
| 0.1 µF capacitor | C2 | 1 |
| NPN transistor | Q2 | 1 |
| Transformer | T1 | 1 |
| Speaker | SP | 1 |
| Momentary push button | S2 | 1 |
| Two-cell battery holder | B1 | 2 |
| Snap conductors and base grid | — | As required |

See the [original manufacturer instructions, project #347](https://www.elenco.com/wp-content/uploads/2017/10/UC50-2.pdf#page=22) for the assembly.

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
- Installable as a full-screen app; everything fits one screen

### Automatic recognition

Automatic recognition is enabled by default.

For audio files, the application estimates the tone, transmission speed and pauses from the complete recording.

For live microphone input, the Boffin tone can be recognized from the first signal. Each beep updates the displayed Morse symbol and the character being assembled. Characters are added to the message after a pause. Recognition can improve as the application learns the sender's rhythm. Other audio sources may take a few seconds to learn.

The decoder is designed to tolerate irregular timing, including children learning Morse code:

| Action | Suggested timing |
| --- | --- |
| Dot | Short press |
| Dash | Longer press, ideally around three dot lengths |
| Pause within a letter | Less than approximately 0.7 seconds |
| Pause between letters | Approximately 1 second |
| Pause between words | Approximately 4 seconds |

Disable automatic recognition to adjust the settings manually.

## Running locally

With Docker and Docker Compose installed:

```bash
docker compose up -d --build
```

Open [http://localhost:8080](http://localhost:8080).

Microphone access from a remote device requires HTTPS. For NAS deployments, adjust the port and reverse-proxy network to match your infrastructure.

## Testing

```bash
node tests/auto.test.js
```

## Deployment

Changes pushed to the `main` branch are automatically deployed to [morse.ivanszky.hu](https://morse.ivanszky.hu) by the [deployment workflow](.github/workflows/deploy.yml).

The workflow deploys `index.html`, the app manifest and icons, and `docs/assets/viewer.html` (served at `/viewer.html`). The Dockerfile and Compose configuration are provided for local hosting.

## Project structure

```text
.
├── index.html              # Browser-based Morse decoder
├── Dockerfile              # Local container image
├── compose.yaml            # Docker Compose configuration
├── docs/assets/            # Hardware drawing, STL model and component data
├── tests/
│   └── auto.test.js        # Automatic recognition tests
└── .github/workflows/
    └── deploy.yml          # Deployment workflow
```

## Roadmap

- [x] Physical Boffin Morse transmitter
- [x] Browser-based microphone decoder
- [x] Audio file support and automatic recognition
- [x] Local Docker deployment
- [x] Include digital assembly diagram
- [x] Include GitHub-viewable 3D model and structured hardware data
- [ ] Include original build photographs
- [ ] Record an end-to-end demonstration
- [ ] Explore micro:bit and Bluetooth integration

## Credits

An independent educational project based on Boffin / Elenco Snap Circuits #347, *Telegraph*. Boffin and Snap Circuits are third-party brands. This project is not affiliated with or endorsed by their manufacturers.
