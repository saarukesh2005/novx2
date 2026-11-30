# NOVX2

**An easy, console-style launcher for PCSX2 & ARMSX2, for Mac and Windows.**

NOVX2 is a free, open-source hobby project. It does not emulate anything by itself: it gives you a smooth, controller-friendly home screen and a simple setup, then starts a real emulator for you:

- **Mac (Apple Silicon):** [ARMSX2](https://github.com/ARMSX2/ARMSX2), which runs natively on M-series chips
- **Windows:** [PCSX2](https://pcsx2.net)

> **Not affiliated** with Sony Interactive Entertainment, the PCSX2 team or the ARMSX2 team.
> NOVX2 never includes a BIOS, games, or any Sony logos, sounds or fonts.
> You must dump the BIOS from **your own console** and use games **you own**.

## Features

- 🎮 Console-style home screen with smooth animations, UI sounds, keyboard and controller support
- 🧭 3-step setup: emulator + BIOS → games folder → controller
- 🗂️ Finds your games (`.iso`, `.chd`, `.cso`, `.zso`, `.bin`, `.gz`) and reads each disc's ID
- 🖼️ Automatic box art (from the community [ps2-covers](https://github.com/xlenore/ps2-covers) collection)
- ✨ One-click looks: **Original**, **Sharp**, **Best**, **Battery saver**
- 🧩 Per-game mods: widescreen, sharper picture (no-interlace), smooth edges, retro CRT look, colour boost, HDR-style colours, HD texture packs, cheats, fast boot, fast-forward speed
- 📳 Controller vibration strength (Off → Max, punchier deep motor) and light menu vibration
- ⬇️ One-click emulator install (ARMSX2 on Mac, PCSX2 on Windows)
- 🏆 Achievements (RetroAchievements) on/off
- ☁️ Cloud saves: memory cards and save states in your iCloud Drive / Google Drive folder
- 🌐 Online play (beta) through fan-run servers
- ⏱️ Play time and "last played" for every game
- 🧩 **Mods & Cheats screen**: tick widescreen, 60 FPS, money, health and more, press OK, and they switch on when you play. NOVX2 works out each game's exact version, then fetches official PCSX2 patches and community cheats for it (or use your own `.pnach` files in the `my-mods` folder)
- 🎮 Any controller works with the PlayStation layout (✕ OK, ○ back, △ options), with ✕ ○ △ □ button hints on screen

### How it works

NOVX2 never changes the emulator itself. For each game it writes a small settings file and starts the emulator with `-gamecfg <file>`, which PCSX2 supports. Achievements, cloud saves and online play are written to the emulator's `PCSX2.ini`, and a backup (`PCSX2.ini.novx2-backup`) is made first.

## Start NOVX2

You need **ARMSX2** (Mac) or **PCSX2** (Windows). Open the emulator once by itself first.

### Download

Get the latest installer from the [Releases](../../releases) page.

- **Mac:** open **NOVX2-…-mac.dmg** → drag **NOVX2** onto **Applications** → open NOVX2. The app isn't notarized, so the first time, right-click it and choose **Open**.
- **Windows:** run **NOVX2-…-windows-setup.exe** → **Install** → **Finish**. No admin password needed. If SmartScreen warns you, click **More info → Run anyway**. (A portable `.zip` is also available.)

Then press **Install ARMSX2 for me** (Mac) or **Install PCSX2 for me** (Windows) in NOVX2's setup. NOVX2 downloads the official emulator from GitHub, checks its fingerprint and installs it.

Both installers are built automatically on GitHub by [`.github/workflows/build.yml`](.github/workflows/build.yml).

### Build it yourself

**Windows** (PowerShell):

```powershell
pip install pywebview pyinstaller pillow
packaging\build_windows.ps1
```

**Mac:**

```bash
conda create -n novx2-build python=3.12 -y
conda run -n novx2-build pip install pywebview pyinstaller
packaging/build_mac.sh "$(conda run -n novx2-build which python)"
```

The app appears in `dist/NOVX2.app`. Copy it to your Applications folder.

### From source (developers)

```bash
python3 server/desktop.py   # app window (needs pywebview)
python3 server/run.py       # or: open in your browser at http://localhost:4330
```

NOVX2 only listens on your own computer.

| Action | Keyboard | Controller |
|---|---|---|
| Move | ← → | D-pad / left stick |
| Play | Enter | Bottom face button |
| Game options | M or ↓ | Top face button / Start |
| Settings | S or ↑ | Select / Share |
| Back | Esc | Right face button |

## Project layout

```
novx2/
├── ui/                 Home screen (HTML, CSS, JavaScript; no build step)
│   ├── app.js          Main screen logic
│   ├── home.js         Game row, background, game info
│   ├── panel.js        Options / settings side panel
│   ├── rows.js         What the panels show
│   ├── wizard.js       First-run setup
│   ├── api.js          Talks to the helper (falls back to demo mode)
│   ├── input.js        Keyboard and controller input
│   └── sound.js        UI sounds made in code
├── server/
│   ├── run.py          Starts NOVX2
│   ├── novx2/          The helper: scanning, covers, presets, launching
│   └── tests/          Tests (pytest)
├── start-novx2.command / start-novx2.bat
├── LICENSE
└── CONTRIBUTING.md
```

## Run the tests

```bash
cd server && python3 -m pytest -q
```

## Not in NOVX2 (needs changes inside the emulator itself)

Rewind, true HDR output, frame generation and real-time AI upscaling can only be built into the emulator's own engine, not a launcher.

## License

[MIT](LICENSE). PCSX2 and ARMSX2 are separate programs with their own licenses (GPL-3.0). NOVX2 only starts them and does not include their code.
