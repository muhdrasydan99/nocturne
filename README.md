<div align="center">
<img src="nocturne_logo.svg" alt="nocturne studio" width="220">
<h1>nocturne</h1>
<p>A desktop songwriting studio with a real-time rhyme highlighter, phonetic analysis, and integrated beat playback.</p>
<p><strong>Latest Release:</strong> <a href="https://github.com/muhdrasydan99/nocturne/releases/tag/v1.2.1"><code>v1.2.1</code></a> · Windows 10/11 (64-bit)</p>
</div>

<p align="center">
<img src="screenshot_v1.2.0.png" alt="Nocturne lyric workspace with track tabs, cadence gutter, and the rhyme inspector on the right" width="100%">
</p>

---

## What's New in v1.2.1

This release is a stability and feel pass: long sheets stay responsive, the chrome animates cleanly, and nothing edits your vault behind your back.

* **Responsive timecode editor.** Rows, time labels, and row states now rebuild only what changed, and playhead/selection lookups are a `bisect` over a cached list instead of a scan over every stamped line — no more stutter while you type next to a playing beat.
* **Smoother chrome.** The sidebar and footer pills no longer repaint twice inside a single frame while their highlight and label swap, which removes the jitter when panels expand, collapse, or switch pages.
* **Frameless profile creator.** Creating a profile opens a card that matches the studio instead of a stock system dialog, with a live avatar preview, inline validation, and the same keyboard behaviour as every other Nocturne dialog.
* **Clean full-screen reading.** The full-screen preview hides its scrollbar, so the canvas is the only thing on screen.
* **Timecoded paste renders correctly.** Inline `[mm:ss.xx]` stamps are absorbed as soon as they arrive, so gutter widths and highlighted spans match the text without leaving the page and coming back.
* **Track-integrity fixes.** Starting a new track in a blank session no longer leaves a stray `Untitled_Track` file in the vault, and clearing the title while auto-save runs no longer renames — or deletes — the file you are working on.
* **Cleanup.** Removed unused helpers, dead branches, and imports. No behaviour change.

<details>
<summary><strong>Highlights from v1.2.0</strong></summary>

* **Unified Dark-Obsidian UI:** locked monochrome palette (`#0E0E13` / `#16171A` surfaces, `1px #232529` hairlines, muted periwinkle accents) across Home, Lyrics, Analysis, and Tools, with vector line icons and improved keyboard focus/accessibility.
* **Neutral Home Dashboard & Browser Tabs:** launches into a time-aware greeting dashboard with track search, recent track cards, and a Quick Scrapbook. Tracks open as browser-style tabs in **Track Explorer** without auto-creating placeholder files.
* **Compact Header & Popup-Free Canvas:** single `46px` lyric header with a live `11–36 pt` font slider and centred title. Removed flickering hover tooltips while keeping tag autocomplete (`@` / `[`) and right-click actions intact.
* **Aligned Right Inspector & Full-Height Rhyme Tab:** grid-aligned **Inspector** (`Syllables`, `Stemp`, `Rhyme Highlight`, `Status`, collapsible sections, and the **SOLID CADENCE** ring) paired with a full-height **Rhyme** tab that scales suggestion counts to the window and inserts picks directly into the editor.
* **Lyric Project List & Lexicon Tools:** the **Lyrics** tab opens on a searchable project list with status tracking and stats pills; **Tools** provides an offline-ready Lexicon manager for curated packs, GitHub word lists, and custom slang.
* **Live Beat Transport:** real audio-derived waveform on a `58px` transport deck with click-to-load, one-click unload, speaker mute, and exact-position pause/resume.
* **Profile Re-Keying & Stability Fixes:** renaming, duplicating, or restoring an encrypted profile re-encrypts vault files under the new folder key, alongside restored panel-layout persistence and cleaner section headers.

</details>

---

## Features

### Workspace & Navigation
* **Five-View Studio:** dedicated views for **Home**, **Lyrics**, **Analysis**, **Tools**, and **Settings**.
* **Home Dashboard:** time-aware studio greeting, track search & filter, recent-track cards with waveform thumbnails, and a **Quick Scrapbook** for loose bars.
* **Track Explorer & Library:** browser-style open tabs with hover close buttons, a saved project list with live previews, and soft-delete to the OS Recycle Bin / Trash.
* **Flexible Layout:** collapsible right-hand inspector and resizable panels with remembered widths and visibility.

### Lyric Editor & Rhyme Tools
* **Live Rhyme Highlighting:** end and internal rhyme detection with optional near-rhyme underlines, highlighting by rhyming syllable or whole word.
* **Cadence & Structure:** live per-bar syllable gutter with flow cadence warnings, inline syllable markers, and an `11–36 pt` live font-size slider.
* **Timecoded Lyrics:** stamp the beat time on any line, edit it in the timecode editor, paste `[mm:ss.xx]` stamps straight into the sheet, or export/import LRC.
* **Offline Rhyme Lookup:** filter rhymes across **English (EN)**, **Bahasa Melayu (BM)**, **Language Packs**, and **Slant Rhymes**, plus custom slang and GitHub word-list imports.
* **Rhyme Checker & Lyrics Analyzer:** side-by-side phonetic similarity scorer, **Pen Meter** rating breakdown, targeted craft exercises, and PDF lyric export.
* **Full-Screen Preview:** distraction-free reading mode with endless auto-scroll (disabled while live `SYNC` is active).

### Beat Player & Profiles
* **Integrated Beat Deck:** load, play, and loop `WAV`, `MP3`, or `FLAC` files with waveform scrubbing and section markers pinned from the player or the waveform.
* **Multi-Profile Vaults:** up to 9 isolated profiles with custom avatars, optional 4–8 digit PIN lock (salted PBKDF2 + authenticated AES-GCM encryption), local `.zip` backup/restore, and passphrase-encrypted **Google Drive** backups.

---

## Keyboard Shortcuts

| Shortcut | Context | Action |
| :--- | :--- | :--- |
| `Ctrl+N` | Global | Start a new track |
| `Ctrl+S` | Global | Save the current track |
| `Ctrl+W` / `Esc` | No text field focused | Save, close the active track, and return to Home |
| `Ctrl+F` | Global | Search inside the current lyrics (brings the editor forward) |
| `Esc` | Lyric search open | Clear and close the search bar |
| `Ctrl+Shift+L` | Editor | Open the lyric cleanup tool |
| `Ctrl+T` / `Ctrl+Enter` | Editor | Stamp the current beat time on the active lyric line |
| `Ctrl+M` | Global | Pin a section marker at the current beat position |
| `M` | No text field focused, beat loaded | Same as `Ctrl+M` |
| `Ctrl+[` / `Ctrl+]`, `Alt+←` / `Alt+→` | Global | Jump to the previous / next marker |
| `Space` | Player / waveform | Play or pause from the current position |
| `Space` | Full-screen preview | Start or pause auto-scroll |
| `Esc` | Full-screen preview | Leave full-screen preview |

---

## Installation (Windows)

1. Download and run `nocturne_setup_v1.2.1.exe`.
2. Follow the setup wizard (default path: `%LOCALAPPDATA%\Programs\Nocturne`; administrator rights are not required).
3. Launch **Nocturne** from the Start menu or desktop shortcut.

> **Upgrading from v1.2.0 or v1.1.0:** existing profiles and tracks are preserved automatically. As a precaution, export a backup via **Settings → Profile → Export Full Profile Backup (.ZIP)** before installing a new build.

Profiles live in a `profiles\` folder next to the executable, one folder per profile; the tracks inside are encrypted when the profile has a PIN. Copying that folder (or exporting a backup) is all it takes to move your work to another machine.

### Optional: Google Drive Backup Setup
1. Enable the **Google Drive API** in a Google Cloud project and create an OAuth client ID for a **Desktop app**.
2. Download the OAuth client JSON file and select it under **Settings → Profile → Connect to Google Drive**.
3. Each cloud export prompts for a backup passphrase — keep it safe, since it is required to decrypt and restore the archive. OAuth credentials stay in your encrypted local profile and are excluded from backups.

---

## Quick Start

1. Select an existing profile or create a new one.
2. Click **+ New Track** (or open a project from **Home** / **Lyrics**) and enter a title.
3. Click **No audio file. Load here.** in the bottom transport bar to load a beat, then pin section markers as needed.
4. Write in the centre canvas — use the right rail to inspect rhymes, compare two words with **Rhyme Checker**, or view your **Pen Meter** score.
5. Save with **Save Track** (or rely on auto-save).

---

## Running & Building from Source

### Prerequisites
* Python 3.10 or newer (packaged builds use Python 3.14)
* The project files: `main.py`, `lyric_engine.py`, `nocturne_security.py`, `nocturne_drive.py`, `dictionaries_data.py`
* [FFmpeg](https://ffmpeg.org/) — recommended as a fallback decoder for beat audio

### Run Locally
```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt numpy librosa
python main.py
```

### Build the App (PyInstaller)
```bat
build.bat
```

This regenerates `nocturne.ico`, bundles everything into a one-folder build at `dist\Nocturne\`, and copies `ffmpeg.exe`, the fonts, and the icon assets next to `Nocturne.exe`. To run the equivalent steps by hand:

```bat
python make_icon.py
pyinstaller --noconfirm --clean Nocturne.spec
```

### Build the Installer (Inno Setup)
After the app build, compile `installer.iss` with [Inno Setup](https://jrsoftware.org/isdl.php) 6 or newer:

```bat
"C:\Program Files\Inno Setup 7\ISCC.exe" installer.iss
```

The script packages `dist\Nocturne\` (excluding `profiles\`) and writes `output\nocturne_setup_v<version>.exe`.

### Releasing a New Version
Bump the version in three places before building — they must agree:

| File | Setting |
| :--- | :--- |
| `main.py` | `APP_VERSION` |
| `installer.iss` | `MyAppVersion` |
| `installer.iss` | `VersionInfoVersion` |

---

## Project Layout

```text
main.py                 Application shell: pages, editor, dialogs, playback
lyric_engine.py         Rhyme index, phonetics, cadence, analysis, vault I/O
nocturne_security.py    PIN hashing, AES-GCM vault encryption, backups
nocturne_drive.py       Google Drive OAuth and encrypted uploads
dictionaries_data.py    Bundled rhyme/slang dictionaries
make_icon.py            Builds the .ico from the vector logo
Nocturne.spec           PyInstaller definition
installer.iss           Inno Setup installer script
build.bat               One-shot release build
```

---

## Notes

* Everything runs offline: rhyme data, cadence analysis, and playback are local. The network is only touched when you export a Google Drive backup or check GitHub for updates.
* Beat audio is decoded by Qt Multimedia first; `ffmpeg.exe` is the fallback for formats the system decoder rejects.
* Profiles are isolated by their own vault key, so renaming or duplicating a profile re-encrypts its files rather than sharing one key across folders.
