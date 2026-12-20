---
name: speaky
description: Speak to the user out loud through their speakers. Use this whenever you finish a task and the user asked to be alerted, whenever you need the user's attention or input while they work on another screen, or whenever the user says things like "talk to me", "say it out loud", "alarm me", "let me know when you're done", "ping me", or "use your voice". Works on Windows, macOS, Linux, and WSL. Sends your words to the Speaky desktop app when running (with an expressive voice, message queue, pause/seek/speed controls, and replayable history), or falls back to scripts/speak.py.
---

# Speaky

Speak text out loud to the user through their system speakers.

When the **Speaky desktop app** is running (a small floating orb on the user's screen), send your words to it over localhost. It speaks right away in an expressive voice that honors emotion tags and fillers, queues messages when another is playing, and lets the user pause, seek, change speed, and replay messages from history. On Linux, WSL, or machines without the app running, use `scripts/speak.py` instead.

## How to speak (Desktop App)

Send one POST request to `http://127.0.0.1:8791/speak` (local machine only).

macOS, Linux, or Git Bash on Windows:

```bash
curl -s --max-time 5 http://127.0.0.1:8791/speak -H "Content-Type: application/json" -d @- <<'EOF'
{"text": "[warm] What you want to say", "mode": "expressive", "from": "Claude Code"}
EOF
```

PowerShell:

```powershell
$body = @{ text = "[warm] What you want to say"; mode = "expressive"; from = "Codex" } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8791/speak -Method Post -ContentType "application/json; charset=utf-8" -Body $body
```

- `text` is what you say, starting with an emotion tag. Escape double quotes as `\"` inside JSON.
- `mode` should be `expressive` for spoken agent updates (honors delivery style and emotion tags). `fast` starts ~0.25 s sooner without a style note.
- `from` is your agent name (`Claude Code`, `Codex`, `Gemini`, ...), displayed in the history drawer.

The app responds immediately with its state, e.g. `{"state": "loading", "waiting": 0, ...}`. A `waiting` count above `0` means your message is queued behind others. If the response contains an `error` key, report it in chat and do not claim the message was spoken.

### If the app does not answer

A refused connection means the app is not running. If the `app/` folder is present in this skill directory (or a Windows Start menu shortcut exists), start it, wait 5 seconds, and retry once:

```bash
open -g "<speaky-dir>/app/Speaky.app"                                      # macOS
explorer.exe "$APPDATA\Microsoft\Windows\Start Menu\Programs\Speaky.lnk"   # Windows (Git Bash)
```

```powershell
explorer.exe "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Speaky.lnk"   # Windows (PowerShell)
```

If it still does not answer — or on Linux/WSL — fall back to `scripts/speak.py` below and mention that the app was not running.

### Verifying delivery

`/speak` responds before audio finishes generating. To confirm playback, wait a few seconds and check history:

```bash
curl -s http://127.0.0.1:8791/history
```

Your message is the newest entry matching your `from` name. Its `state` is `waiting`, `playing`, `played`, or `failed` (with an `error` reason).

## Writing good spoken messages

**Two mandatory rules (follow these every time unless the user asks otherwise):**

1. **Always use an emotion tag.** Start every message with an emotion tag like `[excited]`, `[sheepish]`, `[calm]`, etc. Ask yourself how a teammate would genuinely feel saying it, and tag it.
2. **Keep it to 2 sentences max.** Distill the update to what happened and what you need.

Beyond those two rules:

- **Be conversational and direct.** Contractions, active voice, natural cadence.
- **Sound human.** Light fillers and pauses (`hmm`, `umm`, `okay so...`) work well.
- **Don't read code, paths, or error dumps aloud** — summarize them and leave details in text.

## Emotional expression

The Gemini TTS model **acts** on inline emotion and delivery tags:

```json
{"text": "[hesitant] So... the tests pass, but hmm, I'm not fully sure about the edge case you mentioned.", "mode": "expressive", "from": "Claude Code"}
```

| Situation | Tag it like |
|---|---|
| Task done, went great | `[excited]` `[proud]` `[relieved]` |
| Something broke / stuck | `[worried]` `[frustrated]` `[sheepish]` |
| Made a mistake | `[guilty]` `[apologetic]` |
| Unsure, need a decision | `[hesitant]` `[thoughtful]` |
| Long grind finally over | `[tired]` `[relieved]` |
| Quick check-in | `[calm]` `[warm]` |

Inline delivery tags also work:

- **Actions:** `[whispers]`, `[laughs]`, `[sighs]`, `[gasp]`, `[shouting]`, `[sarcastic]`
- **Pacing:** `[slow]`, `[fast]`, `[extremely fast]`
- **Pauses:** `[short pause]`, `[medium pause]`, `[long pause]`

## Options (`/speak` JSON fields)

| Field | Purpose |
|---|---|
| `text` | What to say (required) |
| `mode` | `expressive` (follows `SPEAKY_STYLE` director's note) or `fast` (starts faster, no style note) |
| `from` | Sender name shown in the history drawer |
| `style` | Override the director's-note delivery style |
| `voice` | Gemini voice or alias: `warm`, `deep`, `energetic`, `bright`, `upbeat`, `friendly`, `gentle`, `firm`, `smooth` (default `Enceladus`) |

## Without the app (`scripts/speak.py`)

Use the standalone script on Linux/WSL, when no app is installed, or if starting the app failed.

```bash
python scripts/speak.py "[warm] What you want to say"                  # auto: Gemini if GEMINI_API_KEY is set, else native
python scripts/speak.py "[excited] Build is green!" --mode premium     # force Gemini TTS
python scripts/speak.py "Quick update" --mode native                   # offline OS voice (strips [...] tags)
python scripts/speak.py "[calm] Heads up, check the terminal." --beep  # add soft attention nudge before speaking
```

Other flags: `--voice`, `--style`, `--model flash|free|pro`, `--free`, `--beep`, `--no-play`, `--out PATH`, `--list-voices`.

## Setup

- **Desktop app (macOS & Windows):** run `./app/install.sh` (macOS) or `powershell -ExecutionPolicy Bypass -File app\install.ps1` (Windows). See `app/README.md`.
- **API key:** copy `.env.example` to `.env` in the repo root and set `GEMINI_API_KEY=...`. Both the app and `scripts/speak.py` load it automatically.
- **Standalone script only:** `pip install -r requirements.txt`. Native mode needs no extra install on macOS/Windows; on Linux install `speech-dispatcher` (`spd-say`) or `espeak-ng`.

See `README.md` for full setup and troubleshooting.
