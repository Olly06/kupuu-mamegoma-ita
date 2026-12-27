# Kupuu!! Mamegoma! (NDS — B53J) — Traduzione Italiana

Progetto di localizzazione italiana per **Kupuu!! Mamegoma!** (Nintendo DS, `MAMEGOMADS3` / `B53J`), testato su hardware reale (3DS + TWiLight Menu++).

## Cosa è tradotto

- **Testi (`1.239 / 1.239` stringhe + 26 stringhe in-place in `arm9.bin`):**
  - `sasaki.db` (`translations/sasaki.json`): 40/40 stringhe guida/tutorial.
  - `event.db` (`translations/event.json`): 406/406 dialoghi ed eventi.
  - `arm9.bin` (`translations/arm9.json`): 793/793 stringhe UI, oggetti, cibo, minigiochi, menu + 26 stringhe in-place.
- **Font e rendering:**
  - `sjis12.NFTR` & `sjis10.NFTR`: alfabeto latino proporzionale + vocali accentate italiane (`àèéìòùÀÈÉÌÒÙ`).
  - `font3d.cat`: vocali accentate clonate dal font 3D nativo.
  - Patch ARM32 in `arm9.bin`: spaziatura dialoghi 8px (`cols × 1,5`), targhetta speaker 8px centrata, tastiera predefinita sul tab `ABC`.
- **Grafica UI (`.cat`):**
  - `title.cat` (*TOCCA QUI!*), `load.cat` (menu principale/salvataggi), `misland.cat` (mappa Isola Mamegoma), `room.cat` (HUD stanza `Mese`/`Sett.` + pulsanti barra inferiore e Sì/No), `note.cat` (Diario completo, 6 pagine), `option.cat` (Opzioni e Microfono), `album.cat` (Album e Concorso Fotografico), `item.cat` (Borsa), `songmenu.cat` / `compose.cat` / `songname.cat` / `singing.cat` (Canto e Crea brano con tasti Do–Si).

## Download su Nintendo 3DS (Universal-Updater)

> **Nota:** Essendo una ROM Nintendo DS (`.nds`), **FBI** non supporta l'installazione diretta via QR code. Usa **Universal-Updater** per scaricarla direttamente sulla SD del 3DS e poi avviala con **TWiLight Menu++**.
> *(La repository deve essere pubblica affinché Universal-Updater possa accedere al file senza autenticazione GitHub.)*

1. Apri **Universal-Updater** sul 3DS.
2. Vai su **Settings (Ingranaggio) -> Select UniStore -> `+` (Add)**.
3. Seleziona l'icona **QR Code** e inquadra il codice qui sotto (oppure inserisci l'URL di `kupuu-mamegoma-ita.unistore`).
4. Apri lo store **Kupuu!! Mamegoma! ITA**, seleziona il gioco e scegli **ROM in `/roms/nds/` (TWiLight Menu++)**.

![QR Code Universal-Updater](qr-universal-updater.png)

## Build

Posiziona la ROM originale giapponese in `rom/Kupuu!! Mamegoma! (Japan).nds`, poi:

```bash
python3 -m venv .venv
.venv/bin/pip install ndspy pillow
PYTHONPATH=. .venv/bin/python -m tools.build
```

La ROM tradotta viene generata in `out/Kupuu_Mamegoma_ITA.nds`.

## Versioni

- **`v1.0.0`** — Traduzione completa di tutti i testi, font NFTR/3D con accenti italiani, patch spaziatura box dialogo e targhetta speaker.
- **`v2.0.0`** — Tastiera `ABC` di default, ultime 26 stringhe ARM9 e traduzione grafica UI (titolo, menu principale, stanza/home, mappa Isola Mamegoma, Diario e Opzioni).
- **`v2.3.0`** — Schermo superiore stanza seamless (`Mese`/`Sett.`, pois/quadretti nativi), pulsanti lucidi senza overlay e schermata Album (`album.cat`) tradotta.
- **`v2.4.0`** — Traduzione completa Borsa (`item.cat`), Canto (`songmenu.cat`), Crea brano (`compose.cat`, `songname.cat`, `singing.cat`, note Do–Si) e compattazione testi schermata Canto.
- **`v3.0.0`** — Localizzazione italiana UI completa al 100% su tutti i 45 archivi `.cat` e distribuzione ROM via GitHub Release + UniStore per Universal-Updater.
