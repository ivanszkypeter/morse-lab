# Boffin Morse-dekóder

Mikrofonos Morse-dekódolás a böngészőben, helyi hangfeldolgozással. Hangfájl, kalibrálás, SOS önteszt.

## Helyi indítás

`docker compose up -d --build`

Nyisd meg a http://localhost:8080 címet. Távoli eszközön HTTPS szükséges a mikrofonhoz. NAS telepítésnél a portot és a reverse proxy hálózatát az infrastruktúrához kell igazítani.

## Telepítés

A `main` ágra kerülő változás automatikusan kikerül a https://morse.ivanszky.hu címre (`.github/workflows/deploy.yml`). Csak az `index.html` kerül ki; a Dockerfile és a compose.yaml helyi futtatáshoz van.
