<div align="center">

# 🦭 Kupuu!! Mamegoma! — Traduzione Italiana

**Localizzazione italiana completa (100%) per Nintendo DS (`MAMEGOMADS3` / `B53J`)**

[![Release](https://img.shields.io/github/v/release/Olly06/kupuu-mamegoma-ita?style=for-the-badge&color=4ea8de)](https://github.com/Olly06/kupuu-mamegoma-ita/releases/latest)
![Platform](https://img.shields.io/badge/Platform-Nintendo%20DS%20%2F%203DS-e63946?style=for-the-badge)
![Localization](https://img.shields.io/badge/Italiano-100%25-2a9d8f?style=for-the-badge)
![Tested](https://img.shields.io/badge/Hardware-3DS%20%2B%20TWiLight%20Menu%2B%2B-6c757d?style=for-the-badge)

</div>

---

## 📥 Download e Installazione

### Nintendo 3DS — Universal-Updater (Consigliato)

<div align="center">
  <img src="qr-universal-updater.png" alt="QR Code Universal-Updater" width="220" />
  <br />
  <sub>Scansiona con <b>Universal-Updater</b> per scaricare la ROM direttamente sulla scheda SD del 3DS</sub>
</div>

<br />

1. Apri **Universal-Updater** sul tuo Nintendo 3DS.
2. Vai su **Settings (Ingranaggio)** → **Select UniStore** → **`+` (Add)**.
3. Tocca l'icona **QR Code** e inquadra il codice qui sopra *(in alternativa inserisci l'URL di [`kupuu-mamegoma-ita.unistore`](https://raw.githubusercontent.com/Olly06/kupuu-mamegoma-ita/main/kupuu-mamegoma-ita.unistore))*.
4. Apri lo store **Kupuu!! Mamegoma! ITA**, seleziona il gioco e scegli **ROM in `/roms/nds/` (TWiLight Menu++)**.
5. Avvia il gioco da **TWiLight Menu++**.

> [!NOTE]
> Trattandosi di una ROM Nintendo DS (`.nds`), **FBI** non supporta l'installazione diretta via QR code. **Universal-Updater** scarica il file direttamente nella cartella corretta sulla SD senza dover estrarre la microSD.

### Download Diretto (SD manuale / Emulatori)

Scarica la ROM già patchata dalla pagina delle release:

➡️ **[Scarica `Kupuu_Mamegoma_ITA.nds` (v3.0.0)](https://github.com/Olly06/kupuu-mamegoma-ita/releases/download/v3.0.0/Kupuu_Mamegoma_ITA.nds)**

---

## ✨ Cosa è tradotto

| Area | Copertura | Dettagli |
| :--- | :---: | :--- |
| **Guida & Tutorial** (`sasaki.db`) | `40 / 40` | `translations/sasaki.json` |
| **Dialoghi & Eventi** (`event.db`) | `406 / 406` | `translations/event.json` |
| **UI, Oggetti, Cibo & Minigiochi** (`arm9.bin`) | `793 / 793` + 26 in-place | `translations/arm9.json` |
| **Grafica UI** (`.cat`) | `45 / 45` archivi | Titolo, menu salvataggi, mappa Isola Mamegoma, HUD stanza, Diario, Opzioni/Microfono, Album & Concorso, Borsa, Canto & Crea brano (note Do–Si) |
| **Font & Rendering** | Completo | `sjis12.NFTR` & `sjis10.NFTR` proporzionali + accenti italiani (`àèéìòùÀÈÉÌÒÙ`), `font3d.cat` con vocali accentate |
| **Patch ARM32** (`arm9.bin`) | Attive | Spaziatura dialoghi 8px (`cols × 1,5`), targhetta speaker 8px centrata, tastiera predefinita sul tab `ABC` |

---

## 🛠️ Build da sorgente

Se vuoi compilare la ROM localmente a partire dalla ROM giapponese originale:

1. Posiziona la ROM originale in `rom/Kupuu!! Mamegoma! (Japan).nds`.
2. Crea l'ambiente Python ed esegui la build:

```bash
python3 -m venv .venv
.venv/bin/pip install ndspy pillow
PYTHONPATH=. .venv/bin/python -m tools.build
```

La ROM tradotta verrà generata in `out/Kupuu_Mamegoma_ITA.nds`.

---

## 📋 Versioni

- **`v3.0.0`** — Localizzazione italiana UI completa al 100% su tutti i 45 archivi `.cat`, distribuzione ROM via GitHub Release e supporto UniStore/QR code per Universal-Updater.
- **`v2.4.0`** — Traduzione completa Borsa (`item.cat`), Canto (`songmenu.cat`), Crea brano (`compose.cat`, `songname.cat`, `singing.cat`, note Do–Si) e compattazione testi schermata Canto.
- **`v2.3.1`** — Fix 3 righe invio foto concorso e allineamento `/ 7 Pag.` in Album.
- **`v2.3.0`** — Schermo superiore stanza seamless (`Mese`/`Sett.`, pois/quadretti nativi), pulsanti lucidi senza overlay e schermata Album (`album.cat`) tradotta.
- **`v2.0.0`** — Tastiera `ABC` di default, ultime 26 stringhe ARM9 e traduzione grafica UI (titolo, menu principale, stanza/home, mappa Isola Mamegoma, Diario e Opzioni).
- **`v1.0.0`** — Traduzione completa di tutti i testi, font NFTR/3D con accenti italiani, patch spaziatura box dialogo e targhetta speaker.
