# Changelog

All notable changes to **Speaky** are documented here.

## [2.0.0] - 2026-12-20

### Added
- **Speaky Desktop App (`app/`)** for macOS and Windows:
  - **Warm local streaming server (`http://127.0.0.1:8791`):** keeps Gemini connected and streams 24 kHz PCM audio as it arrives (~0.4–0.65 s to first sound).
  - **Frameless floating Corner Orb UI:** always-on-top orb that expands into a minimalist resizable text input, playback controls (pause/resume, ±5 s seek, `0.5×`–`2×` pitch-preserving speed via `stretch.py`), and folds back cleanly.
  - **Message queue & replayable history drawer:** agent messages wait their turn without cutting each other off; every message is saved locally as `.json` + `.mp3` for instant replay.
  - **Global hotkeys across apps:**
    - Show / hide input bar: `Control+Shift+S` (macOS) · `Control+Alt+S` (Windows).
    - Speak selected text in `expressive` mode (with clipboard save/restore and fallback): `Control+Shift+R` (macOS) · `Control+Alt+R` (Windows).
  - **Portable one-command installers:** `app/install.sh` (macOS `.venv` + `Speaky.app`) and `app/install.ps1` (Windows `.venv` + Start menu shortcut via `windows-shortcut.ps1`) with zero hardcoded machine paths.
- **Updated Agent Skill (`SKILL.md`):** agents now speak directly through the running desktop app (`POST /speak` with `mode: "expressive"` and `from` sender labels, plus `/history` verification) and seamlessly fall back to `scripts/speak.py` on Linux/WSL or when the app isn't running.

### Improved
- Low-latency WASAPI audio output on Windows (~50 ms buffer vs. ~180 ms default MME) and 2-minute Gemini keep-alive with `/warm` pre-connect.
- Clear error message in `app/server.py` when `GEMINI_API_KEY` is missing.
- Expanded `.gitignore` for `.venv/`, `history/`, `*.mp3`, `.DS_Store`, and logs.

### Preserved
- Standalone `scripts/speak.py` remains untouched, keeping full macOS, Windows, Linux, and WSL audio routing, `.env` auto-loading, native offline fallback, and opt-in `--beep`.

---

## [1.0.0] - 2026-07-05

### Added
- Initial public release of Speaky: cross-platform CLI voice-notification skill (`scripts/speak.py`) supporting Gemini TTS expressive emotion cues and offline native OS speech synthesis.
- *(2026-07-06 follow-up commits)* Automatic `.env` loading, WSL audio routing through Windows, and opt-in `--beep` attention nudge.
