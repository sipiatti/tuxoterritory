# Tuxo Territory (v0.4.0)

**Tuxo Territory** egy körökre osztott, csempés, taktikai roguelike és beépített JSON-alapú pályaszerkesztő a Tuxo-univerzumban (*Wolfenstein: Enemy Territory*, *DoomRL* és *Temple of Torment* ihletésével).

A turn-based, tile-based tactical roguelike and built-in JSON map editor in the Tuxo universe featuring **3 full playable episodes**, **15 handcrafted zones**, and **6 procedural mini-dungeons**.

## Epizódok / Episodes

1. **1. Epizód: Fueldump** — 5 antarktiszi zóna (*Jégtábor*, *Befagyott folyó*, *Jégalagút*, *Külső kapu*, *Üzemanyagraktár*), 2 procedurális mellék-dungeon (*Jégpince*, *Bunker Raktár*), 3 üzemanyagtartály és **Dr. Fagyos**.
2. **2. Epizód: Siwa Oázis** — 5 sivatagi zóna (*Oázis Tábor*, *Vízszivattyú és Barlang*, *Óvárosi Romok*, *Óvárosi Fal*, *Helyőrség*), 2 procedurális mellék-dungeon (*Ősi Ciszterna*, *Sivatagi Katakombák*), 2 páncéltörő Pak ágyú és **Délibáb ezredes**.
3. **3. Epizód: Aranyláz (Goldrush)** — 5 városi-banki zóna (*Szövetséges Udvar*, *Főtér és Barikádok*, *Bank tér*, *Páncélterem*, *Menekülő Teherautó Udvar*), 2 procedurális mellék-dungeon (*Földalatti Szerelőműhely*, *Bankcsatorna*), sérült tank, 2 aranyláda, menekülő teherautó és **Aranyfog tábornok**.

## Fő funkciók / Key Features

- **Fejlődés, perkek és felszerelés:** XP és szintlépés 6 taktikai perkkel (*Vastoll*, *Mesterlövész*, *Fedezékszakértő*, *Gyors kéz*, *Gránátos*, *Páncélos pingvin*), 4 fegyver (köztük a feloldható **Jégkockaszóró** [4]), **3x3 AoE Fagygránát** ([T]), **Páncélmellény** (50% sebzéselnyelés), Karakterlap ([I]).
- **Csapattársak és küldetések:** toborozható **Dr. Pingu** (Szanitéc) és **Kovács Tux** (Mérnök), küldetésnapló ([J]), csapatparancs ([C]: Követ / Várakozik).
- **Teljes kampánymentés és betöltés:** 3 mentési hely + Gyorsmentés ([F5] / [F9]) és epizód-címkés Mentés/Betöltés ablak ([F6]), a ~/.local/share/tuxoterritory/saves/ mappába.
- **Beépített JSON pályaszerkesztő ([F2] / --editor):** 33 csempe, 18 spawn elem, Undo/Redo, görgethető Pálya megnyitása lista és azonnali Tesztelés mód.
- **Procedurális zene és hangeffektek:** [M] (zene), [Shift+S] (effektek), valamint kattintható visszajelző ikonok a főmenüben és a HUD-on.

## Telepítés (.deb csomagból) / Installing from .deb

~~~bash
sudo apt install ./tuxoterritory_0.4.0_all.deb
tuxoterritory
~~~

## Indítás forrásból / Running from source

~~~bash
./tuxoterritory.sh            # Főmenü / Main Menu
./tuxoterritory.sh --editor   # Pályaszerkesztő / Map Editor
./tuxoterritory.sh --mute     # Némítva / Muted
./tuxoterritory.sh --lang en  # Angol felület / English UI
~~~

## Tesztek / Tests

~~~bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 -m unittest discover -s tests -v
~~~

## Licenc és betűtípus / License & Font Attribution

- **Kód és grafika:** MIT License (c) 2026 Siposs Attila (lásd LICENSE).
- **Betűtípus:** Baloo 2 — SIL Open Font License 1.1 (lásd tuxoterritory/assets/fonts/OFL.txt).
