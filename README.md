# Boffin Morse-dekóder

Mikrofonos Morse-dekódolás a böngészőben, helyi hangfeldolgozással. Hangfájl, kalibrálás, SOS önteszt.

## Helyi indítás

`docker compose up -d --build`

Nyisd meg a http://localhost:8080 címet. Távoli eszközön HTTPS szükséges a mikrofonhoz. NAS telepítésnél a portot és a reverse proxy hálózatát az infrastruktúrához kell igazítani.

## Automatikus felismerés
Alapból bekapcsolva. Fájlnál a teljes felvételből méri ki a hangot, a sebességet és a szüneteket. Mikrofonnál folyamatos: a Boffin hangját az első jeltől ismeri, minden sípolás után azonnal mutatja a jelet és a belőle épülő betűt; a betű a szünet után kerül az üzenetbe, és a ritmus megismerésével még javulhat. Más hangforrást néhány másodperc alatt tanul meg. Gyerekes, egyenetlen kopogtatásnál türelmes szünetekkel dolgozik: kb. 0,7 mp alatti szünet még a betűn belül van, a betűk között várj kb. 1 mp-et, szóközhöz 4 mp-et. Kézi beállításhoz kapcsold ki.

Teszt: `node tests/auto.test.js`

## Telepítés

A `main` ágra kerülő változás automatikusan kikerül a https://morse.ivanszky.hu címre (`.github/workflows/deploy.yml`). Csak az `index.html` kerül ki; a Dockerfile és a compose.yaml helyi futtatáshoz van.
