<div align="center">
  <img src="nocturne_logo.svg" alt="nocturne studio" width="220">
  <h1>nocturne</h1>
  <p>A desktop songwriting studio with a real-time rhyme highlighter, phonetic analysis, and integrated beat playback.</p>
  <p><strong>Latest Release:</strong> <code>v1.2.0</code> · Windows</p>
</div>

<p align="center">
<img width="1600" height="960" alt="{11E1C637-3761-416F-B5C5-1E79F475880A}" src="https://github.com/user-attachments/assets/081f3e03-84c5-4eb9-b6b9-22a7f7a3605a" />

</p>

---

## What's New in v1.2.0

* **Unified Dark-Obsidian UI:** Locked monochrome palette (`#0E0E13` / `#16171A` surfaces, `1px #232529` hairlines, muted periwinkle accents) across Home, Lyrics, Analysis, and Tools, with vector line icons and improved keyboard focus/accessibility.
* **Neutral Home Dashboard & Browser Tabs:** Launches into a time-aware greeting dashboard with track search, recent track cards, and a Quick Scrapbook. Tracks open as browser-style tabs in **Track Explorer** without auto-creating placeholder files.
* **Compact Header & Popup-Free Canvas:** Single `46px` lyric header with a live `11–36 pt` font slider and centred title. Removed flickering hover tooltips while keeping tag autocomplete (`@` / `[`) and right-click actions intact.
* **Aligned Right Inspector & Full-Height Rhyme Tab:** Grid-aligned **Inspector** (`Syllables`, `Stemp`, `Rhyme Highlight`, `Status`, collapsible tools/status sections, and **SOLID CADENCE** ring) paired with a full-height **Rhyme** tab that dynamically scales suggestion counts to window height and inserts picks directly into the active editor.
* **Lyric Project List & Lexicon Tools:** The **Lyrics** tab opens on a searchable project list with status tracking (`Work in Progress`, `Draft`, `Completed`) and stats pills; **Tools** provides an offline-ready Lexicon manager for curated packs, GitHub word lists, and custom slang.
* **Live Beat Transport:** Real audio-derived waveform on a `58px` transport deck with direct click-to-load (`No audio file. Load here.`), one-click unload (`×`), speaker-click mute, and exact-position pause/resume.
* **Profile Re-Keying & Stability Fixes:** Renaming, duplicating, or restoring an encrypted profile automatically re-encrypts vault files under the new folder key, alongside restored panel layout persistence and cleaner literal section headers.

---

## Features

### Workspace & Navigation
* **Five-View Studio:** Dedicated tabs for **Home**, **Lyrics**, **Analysis**, **Tools**, and **Settings**.
* **Home Dashboard:** Time-aware studio greeting, track search & filter, recent-track cards with waveform thumbnails, and a **Quick Scrapbook** for loose bars.
* **Track Explorer & Library:** Browser-style open tabs with hover close buttons, saved project list with live previews, and soft-delete to the OS Recycle Bin / Trash.
* **Flexible Layout:** Collapsible right-hand inspector and resizable panels with remembered widths and visibility.

### Lyric Editor & Rhyme Tools
* **Live Rhyme Highlighting:** End and internal rhyme detection with optional near-rhyme underlines, highlighting by rhyming syllable or whole word.
* **Cadence & Structure:** Live per-bar syllable gutter with flow cadence warnings, inline syllable markers, and a `11–36 pt` live font-size slider.
* **Offline Rhyme Lookup:** Filter rhymes across **English (EN)**, **Bahasa Melayu (BM)**, **Language Packs**, and **Slant Rhymes**, plus custom slang and GitHub word list imports.
* **Rhyme Checker & Lyrics Analyzer:** Side-by-side phonetic similarity scorer, **Pen Meter** rating breakdown, targeted craft exercises, and PDF lyric export.
* **Full-Screen Preview:** Distraction-free reading mode with endless auto-scroll (disabled while live `SYNC` is active).

### Beat Player & Profiles
* **Integrated Beat Deck:** Load, play, and loop `WAV`, `MP3`, or `FLAC` files with waveform scrubbing and timestamp markers pinned from the player or waveform.
* **Multi-Profile Vaults:** Up to 9 isolated profiles with custom avatars, optional 4–8 digit PIN lock (salted PBKDF2 + authenticated AES-GCM encryption), local `.zip` backup/restore, and passphrase-encrypted **Google Drive** backups.

---

## Keyboard Shortcuts

| Shortcut | Context | Action |
| :--- | :--- | :--- |
| `Ctrl+F` | Editor | Search within the current lyrics |
| `Ctrl+M` | Global | Pin a marker at the current beat position |
| `Ctrl+T` | Editor | Insert a timestamp on the current lyric line |
| `Space` | Player / Waveform | Play or pause the beat from its current position |
| `Space` | Full-Screen Preview | Start or pause auto-scroll |
| `Esc` | Lyric Search Open | Clear and hide the lyrics search bar |
| `Esc` | Full-Screen Preview | Exit full-screen preview |
| `Esc` / `Ctrl+W` | Outside Text Fields | Save pending edits, close the active track, and return to Home |

---

## Installation (Windows)

1. Download and run `nocturne_setup_v1.2.0.exe`.
2. Follow the setup wizard (default path: `%LOCALAPPDATA%\Programs\Nocturne`; administrator rights are not required).
3. Launch **Nocturne** from the Start menu or desktop shortcut.

> **Upgrading from v1.1.0:** Existing profiles and tracks are preserved automatically. As a precaution, export a backup via **Settings → Profile → Export Full Profile Backup (.ZIP)** before installing a new build.

### Optional: Google Drive Backup Setup
1. Enable the **Google Drive API** in a Google Cloud project and create an OAuth client ID for a **Desktop app**.
2. Download the OAuth client JSON file and select it under **Settings → Profile → Connect to Google Drive**.
3. Each cloud export prompts for a backup passphrase—keep it safe, as it is required to decrypt and restore the archive. OAuth credentials stay in your encrypted local profile and are excluded from backups.

---

## Quick Start

1. Select an existing profile or create a new one.
2. Click **+ New Track** (or open a project from **Home** / **Lyrics**) and enter a title.
3. Click **No audio file. Load here.** in the bottom transport bar to load a beat, then pin section markers as needed.
4. Write in the centre canvas—use the right rail to inspect rhymes, compare two words with **Rhyme Checker**, or view your **Pen Meter** score.
5. Save your progress with **Save Track** (or rely on auto-save).

---

## Running & Building from Source

### Prerequisites
* Python 3.10+
* Project files (`main.py`, `lyric_engine.py`, `requirements.txt`)
* [FFmpeg](https://ffmpeg.org/) *(recommended as a fallback decoder for beat audio)*

### Run Locally
```bash
pip install -r requirements.txt numpy librosa
python main.py
