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
