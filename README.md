<p align="center">
  <img src="logo/promptinglive.svg" width="120" alt="PromptingLive logo"/>
</p>

<h1 align="center">PromptingLive</h1>
<p align="center"><em>Free open-source stage prompter for live bands — lyrics, chords & iPad sync</em></p>

<p align="center">
  <img src="https://img.shields.io/badge/platform-macOS-lightgrey?logo=apple"/>
  <img src="https://img.shields.io/badge/platform-Windows-0078d4?logo=windows"/>
  <img src="https://img.shields.io/badge/python-3.12+-blue?logo=python"/>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="License: GPL-3.0"/></a>
  <img src="https://github.com/jfpucheu/promptinglive/actions/workflows/pr-build.yml/badge.svg" alt="CI"/>
</p>

<p align="center">
  <a href="https://promptinglive.com/">🌐 Website — promptinglive.com</a>
</p>

> **Free alternative to ProPresenter, OnSong and SongShow Plus** — display lyrics and chords on stage screens with real-time iPad sync and Bluetooth pedal support.

---

## Screenshots

| Control window | Prompter | Editor |
|---|---|---|
| ![Control](docs/screen-control.png) | ![Prompter](docs/screen-prompter.png) | ![Editor](docs/screen-editor.png) |

---

## Overview

PromptingLive is a **macOS and Windows** app for displaying lyrics and chords live on stage. Built for bands with multiple singers: each vocalist can be color-coded, chords are displayed above lyrics, and everything scrolls smoothly from the sound desk.

**Key features**

- Load a folder of numbered `.prompt` files — setlist order is automatic; external edits are reloaded live, without losing the current song
- Full-screen display on one or several screens (projector, stage TV…) — right-click a screen button to identify it
- Smooth scrolling and auto-scroll with 10 speed levels, adjustable per song (`Vitesse:`)
- Keyboard shortcuts: ↑↓ scroll, ←→ previous/next song, `S` auto-scroll, `A` show/hide chords, `Ctrl ±` zoom
- Bluetooth HID pedal: manual mode (scroll, next/previous song) or auto-scroll mode (one press starts/pauses, the next song follows at the end)
- iPad/tablet sync in any browser, no app to install: follow the prompter, or use the tablet as a remote control
- Chords aligned exactly above the lyrics, even with different chord and lyric sizes; transposition per song (`Transposition:`)
- Per-singer and per-section color coding
- Built-in WYSIWYG editor with live preview
- Optional stage clock on the prompter screen
- The computer and the iPad never go to sleep during the show
- Free and open source (GPL-3.0)

---

## Installation (development)

Requires Python **3.10 or newer** (3.12 recommended, same as CI). The Python 3.9 bundled with Apple's command line tools no longer receives security fixes.

**macOS**
```bash
git clone https://github.com/jfpucheu/promptinglive.git
cd promptinglive
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./run.sh
```

**Windows**
```powershell
git clone https://github.com/jfpucheu/promptinglive.git
cd promptinglive
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

---

## Download

Head to the [**Releases**](https://github.com/jfpucheu/promptinglive/releases) page to download the latest build:

| Platform | File |
|----------|------|
| macOS Intel (x86_64) | `PromptingLive-apple-intel.zip` |
| macOS Apple Silicon (M1/M2/M3) | `PromptingLive-apple-silicon.zip` |
| Windows 10/11 (x64) | `PromptingLive-windows-x64.zip` |

**macOS** — Unzip and drag `PromptingLive.app` to your Applications folder.

> **macOS security**: the app is not notarized by Apple. On first launch, macOS may silently block it. Open a Terminal and run:
> ```bash
> xattr -dr com.apple.quarantine /Applications/PromptingLive.app
> ```
> Then launch the app normally.

**Windows** — Unzip `PromptingLive-windows-x64.zip` anywhere and run `PromptingLive.exe`.

> **Windows security**: SmartScreen may show a warning on first launch. Click **More info** then **Run anyway**. This only happens once.

---

## `.prompt` file format

Song files are plain text with a lightweight syntax.

### Header

```
Titre: Amazing Grace
TailleParoles: 32
TailleAccords: 18
CouleurSection: jaune
CouleurAccords: gris
Vitesse: 2

@Vanessa: Rouge
@Guillaume: Bleu
@Armelle: Violet
```

| Key | Description | Default |
|-----|-------------|---------|
| `Titre:` | Song title | filename |
| `Notes:` | Note shown at the top of the song (e.g. `Capo 2`) | — |
| `TailleParoles:` | Lyrics font size | `28` |
| `TailleAccords:` | Chord font size | `18` |
| `TailleSection:` | Section label font size | `16` |
| `CouleurSection:` | Section label color | `#AAAAAA` |
| `CouleurAccords:` | Chord color | `#888888` |
| `AfficherAccords:` | Show chords: `oui` / `non` | `oui` |
| `Transposition:` | Transpose every chord by N semitones (−24 to +24) | `0` |
| `Vitesse:` | Auto-scroll speed for this song (1–10) | _(global speed)_ |
| `@Name: color` | Defines a singer's color | — |

### Content

```
[Intro]
(Acoustic guitar — capo 2)
G         Cmaj7/E
Amazing grace, how sweet the sound

[Verse 1]@Vanessa
D          G
That saved a wretch like me @Guillaume
```

| Syntax | Effect |
|--------|--------|
| `[Section]` | Section label |
| `[Section]@Name` | Entire section in that singer's color |
| `Line @Name` | Individual line in that singer's color |
| `(text in parentheses)` | Stage note / direction (italic grey) |
| Short line above lyrics | Chord line (smaller font) |

### Available colors

`rouge` `bleu` `vert` `orange` `jaune` `violet` `cyan` `rose` `blanc` `gris` — or in English: `red` `blue` `green` `yellow` `purple` `pink` `white` `gray`

Or any hex code: `#FF8800`

### Setlist order

Prefix files with a number to define the order:

```
01_Amazing Grace.prompt
02_Hallelujah.prompt
03_Le Reve du Pecheur.prompt
```

---

## Usage

### Running a show

1. Open PromptingLive and select your songs folder
2. Connect your projector or stage TV — external screens are selected automatically under **Display on** (right-click a screen to identify it)
3. Use the control window to navigate and adjust speed
4. Click **Launch** to start (double-click a song to start from it)

### Keyboard shortcuts (prompter mode)

| Key | Action |
|-----|--------|
| `↑` / `↓` / `Space` | Scroll |
| `→` / `Page Down` | Next song |
| `←` / `Page Up` | Previous song |
| `S` | Start / pause auto-scroll |
| `A` | Show / hide chords |
| `Ctrl +` / `Ctrl -` | Zoom in / out |
| `Esc` | Close the prompter |

### Bluetooth pedal

Any Bluetooth pedal recognized as an HID keyboard is supported natively. The key filter works regardless of which window is focused — no need to keep the prompter in the foreground.

**Manual mode** (default)

| Gesture | Action |
|---------|--------|
| Pedal down (`↓`) | Scroll down |
| 2 presses at bottom of page | Next song |
| Pedal up (`↑`) | Scroll up |
| 2 presses at top of page | Previous song |

**Auto-scroll mode** (*Auto-scroll* checked in the control window)

| Gesture | Action |
|---------|--------|
| Any press | Start / pause auto-scroll |
| Press at the bottom of the song | Go to the next song (press again to start it) |

The pedal can be **enabled/disabled** and its **scroll speed** set independently in the control window (*Settings* tab).

Recognized keys: `↓`, `Space`, `F5` (down) — `↑`, `F6` (up). If your pedal sends different keys, edit `_PEDAL_DOWN_KEYS` / `_PEDAL_UP_KEYS` in `main.py`.

### iPad sync

On the same Wi-Fi network, open a browser on your iPad and go to:

```
http://<computer IP>:8765
```

The address is shown in the control window (**Copy** button), also as `http://promptinglive.local:8765`. Any browser works (iPad, Android tablet, laptop).

The **Mode** button switches between two modes:
- **Follower** (default) — the tablet shows the lyrics and follows the scroll and auto-scroll in real time
- **Remote** — the tablet becomes a remote control: previous/next song, scroll, auto-scroll, jump to any song in the setlist

The tablet screen stays awake during the show.

> **Network & security** — the iPad server has no password: any device on the same network can read the lyrics and control the prompter, like a remote. On public Wi-Fi (venues, festivals), prefer a dedicated network or your phone's hotspot. Websites opened on the computer or the tablet cannot control the prompter (origin checks, DNS-rebinding protection).

---

## Build & Release

**macOS**
```bash
# Regenerate icon (if changed)
python logo/make_icns.py

# Build the app
./build.sh
# → dist/PromptingLive.app
```

**Windows**
```powershell
.venv\Scripts\pip install pyinstaller pillow
.venv\Scripts\pyinstaller promptinglive.spec --clean --noconfirm
# → dist\PromptingLive\PromptingLive.exe
```

GitHub Actions runs the tests and automatically produces macOS (Intel + Apple Silicon) and Windows binaries on any `v*` tag push:

```bash
git tag -a v1.5.1 -m "PromptingLive 1.5.1"
git push origin v1.5.1
```

The tag also sets the version shown by macOS for the app.

---

## FAQ

**App doesn't start (no window, no error) — macOS**
> macOS silently blocks unsigned downloaded apps. Open a Terminal and run:
> ```bash
> xattr -dr com.apple.quarantine /Applications/PromptingLive.app
> ```
> Then relaunch normally.

**Windows SmartScreen blocks the launch**
> Click **More info** in the warning window, then **Run anyway**. This only happens on first launch for unsigned executables.

**macOS says "unidentified developer"**
> Right-click → **Open** on `PromptingLive.app`. Confirm in the dialog. Only needed once.

**External screen doesn't go full screen**
> Make sure the external display is detected by the system (macOS: System Settings → Displays). External screens are selected automatically under **Display on**; if you plugged one in after startup, click the refresh button next to **Display on**, then relaunch the prompter.

**iPad won't connect**
> - Make sure the computer and iPad are on the **same Wi-Fi network**
> - The IP address is shown in the control window (e.g. `http://192.168.1.10:8765`)
> - Temporarily disable the macOS firewall if the connection fails (System Settings → Network → Firewall)
> - Some corporate networks block local device-to-device connections

**iPad scroll is out of sync with the main screen**
> Sync is line-number based. If font sizes differ significantly between the screen and the iPad, the displayed line may be slightly off — this is expected.

**Chords are misaligned with lyrics**
> PromptingLive only offers **monospace** fonts (Courier New, Menlo, Monaco, Andale Mono, and PT Mono, which is embedded). Chord lines must be spaced as in any monospace editor: each chord starts above the letter it belongs to.

**A song doesn't appear in the list**
> Files must have the `.prompt` extension and be in the selected folder. Files without a numeric prefix are shown last.

**App won't close when an iPad is connected**
> Close the control window (red button). All windows and the web server close together. If the app stays in the background, force-quit with `Cmd+Q`.

**Editing a `.prompt` file in an external editor**
> PromptingLive watches the folder automatically. Any change saved in an external editor is reloaded live without restarting the app.

---

## License

PromptingLive is free and open source software, released under the [GNU General Public License v3.0](LICENSE) or later.

You may use, study, share and modify it. If you distribute a modified version, it must stay open source under the same license.

Copyright © 2025–2026 jfpucheu
