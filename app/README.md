# Speaky Desktop App

A lightweight, frameless floating orb for **macOS** and **Windows**: type text, highlight text in any app, or let your coding agents send spoken updates — all streamed straight to your speakers.

The desktop app lives in `app/` and leaves `scripts/speak.py` untouched, reusing only its voice aliases, delivery style, prompt template, and `.env` loader.

## Install & Run

### macOS

```bash
./app/install.sh
# Add GEMINI_API_KEY=... to .env in the repo root, then launch:
open app/Speaky.app
```

### Windows (PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File app\install.ps1
# Add GEMINI_API_KEY=... to .env in the repo root, then launch "Speaky" from your Start menu
```

Both installers create a local `.venv` in the repo root and configure the native launcher automatically (you can override the Python path with `SPEAKY_PYTHON`). To run directly from a terminal:

```bash
# macOS
.venv/bin/python app/orb.py

# Windows
.venv\Scripts\python.exe app\orb.py
```

The orb appears in the bottom-right corner, above every window.

| | macOS | Windows |
|---|---|---|
| Launch without terminal | Open `app/Speaky.app` (or drag it to the Dock) | Start menu → **Speaky** (created by `app\install.ps1` / `app\windows-shortcut.ps1`) |
| Log file | `~/Library/Logs/Speaky.log` | `%LOCALAPPDATA%\Speaky\Speaky.log` |
| Quit | Right-click Dock icon → Quit, or `Command+Q` | Right-click taskbar icon → Close window, or `Alt+F4` |
| Show / hide input line | **`Control+Shift+S`** | **`Control+Alt+S`** |
| Speak selected text | **`Control+Shift+R`** | **`Control+Alt+R`** |
| Virtual desktops | Visible on all Spaces and over full-screen apps | Visible on the active desktop |

> **macOS note:** `Control+Shift+R` sends `Command+C` to read highlighted text, then restores your clipboard. Grant Accessibility permission to **Speaky** (`app/Speaky.app`) in **System Settings → Privacy & Security → Accessibility** so macOS allows it to copy selections.

## Controls

On Windows, read **Command** as **Control**.

| Action | Result |
|---|---|
| Type, then press **Command+Enter** or click the orb | Speak the text |
| **Enter** | Insert a newline (grows up to 6 lines, then scrolls) |
| Click the orb while speaking | Pause / resume (works on the folded orb too) |
| Click the stop (square) button | End current message; start the next queued message |
| Click the clock icon | Open history drawer (played, playing, and "Up next" queue) |
| Click a history row | Replay that message immediately (queued items follow) |
| Click the sliders icon (while speaking) | Swap input bar for playback controls: −5 s, seek bar, +5 s, speed (`0.75×`–`2×`) |
| Click **×** | Clear text (**Command+Z** restores it) |
| Drag the orb | Move it anywhere; the input line opens toward screen center |
| Drag top/side edge or corner | Resize height/width manually; double-click top edge to auto-fit again |
| **Escape** | Step back: close history → close playback controls → clear text → fold into orb |
| Click arrow, or click orb on empty box | Fold line into the orb |
| Global show/hide hotkey | Show input line and focus it, or hide and return focus to previous app |
| Global speak-selection hotkey | Speak highlighted text in `expressive` mode (falls back to clipboard if nothing is selected) |

## Local HTTP API

The warm server listens on `http://127.0.0.1:8791` (localhost only):

```bash
curl -X POST http://127.0.0.1:8791/speak \
  -H 'Content-Type: application/json' \
  -d '{"text": "[excited] The build is green.", "mode": "expressive", "from": "Claude Code"}'
```

| Endpoint | Purpose |
|---|---|
| `POST /speak` | Queue `text` to speak. Optional: `mode` (`fast`\|`expressive`), `voice`, `style`, `from` |
| `POST /pause`, `/resume` | Pause or resume playback |
| `POST /stop` | Stop current message and start next queued message |
| `POST /play` | Replay a history message by `{"id": "..."}` |
| `GET /history` | Newest 50 messages (oldest first): `id`, `text`, `from`, `time`, `state`, `error` |
| `POST /warm` | Pre-open the connection to Gemini ahead of speaking |
| `POST /seek` | Seek within buffered audio (`{"seconds": 12.5}`) |
| `POST /speed` | Set playback speed (`{"speed": 1.25}`, range `0.5`–`2.0`) |
| `GET /status` | Live state (`idle`\|`loading`\|`speaking`\|`paused`), `progress`, `position`, `loaded`, `duration`, `speed`, `error`, `first_audio_ms`, `waiting`, `version` |

Run the server headless without the orb: `.venv/bin/python app/server.py`.

## Modes

| `mode` | Model | Typical first sound | Notes |
|---|---|---|---|
| `fast` (default in UI) | `gemini-3.8-flash-lite-tts` | ~0.4–0.5 s | Reads text and `[emotion]` tags; no director's-note style |
| `expressive` (default for agents & selection hotkey) | `gemini-3.1-flash-tts-preview` | ~0.65 s | Uses Speaky's director's-note style (`SPEAKY_STYLE`) |

## History

Messages are saved under `history/YYYY-MM/` (override with `SPEAKY_HISTORY`):

```text
history/2026-12/2026-12-20_073000_claude-code.json   # text, sender, timestamp, voice, mode
history/2026-12/2026-12-20_073000_claude-code.mp3    # saved audio for instant replay
```

Replays stream directly from the `.mp3` file without calling Gemini again. Delete files in `history/` while Speaky is closed to clear them.

## Architecture

| File | Responsibility |
|---|---|
| `server.py` | Warm streaming server, Gemini TTS client, queue, MP3/JSON history, and JSON API |
| `stretch.py` | WSOLA pitch-preserving time-stretching for speed control |
| `orb.py` | Shared PyWebView floating window bootstrap |
| `orb.html` | Floating orb UI, expandable editor, playback bar, and history drawer |
| `orb_mac.py` / `selection_mac.py` | macOS positioning, all-Spaces overlay, `Control+Shift+S/R` hotkeys, and selection capture |
| `orb_windows.py` / `selection_windows.py` | Windows DPI-aware positioning, transparency, WASAPI low-latency audio, `Control+Alt+S/R` hotkeys, and selection capture |
| `install.sh` / `Speaky.app` | Portable macOS `.venv` installer and Dock app bundle |
| `install.ps1` / `windows-shortcut.ps1` / `Speaky.ico` | Portable Windows `.venv` installer and Start menu shortcut builder |
