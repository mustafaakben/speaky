<p align="center">
  <img src="assets/speaky.png" alt="Speaky - Hear when your agent needs you" width="100%">
</p>

# Speaky

**Give your coding agent a voice — plus a lightweight floating desktop orb for instant, replayable speech.**

Speaky lets any AI coding agent (Claude Code, Codex, Cursor, Gemini CLI, Aider, or your own scripts) speak task updates out loud through your speakers, so you can step away and know the moment a build finishes or an agent needs your input.

---

## Two ways to use Speaky

### 1. Speaky Desktop App *(macOS & Windows — New in v2.0)*
A tiny, frameless floating orb (`app/`) backed by a warm local streaming server (`http://127.0.0.1:8791`):

- **Fast first sound (~0.4–0.65 s):** stays warm in memory and streams Gemini audio directly to your speakers while it generates.
- **Agent message queue:** multiple agents can send updates without cutting each other off — messages play in order.
- **Replayable history drawer:** every spoken message is archived locally (`history/YYYY-MM/`) as `.json` + `.mp3` and can be replayed with one click.
- **Full playback controls:** pause/resume, stop/skip to next queued message, ±5 s seek bar, and pitch-preserving speed control (`0.5×`–`2×`).
- **Global hotkeys from any app:**
  - **Show / hide input bar:** `Control+Shift+S` (macOS) · `Control+Alt+S` (Windows)
  - **Speak highlighted text:** `Control+Shift+R` (macOS) · `Control+Alt+R` (Windows)

### 2. Standalone CLI Script *(macOS, Windows, Linux, WSL)*
`scripts/speak.py` works anywhere with zero background daemon:

- **Premium (Gemini TTS):** expressive voice that acts on emotion tags (`[excited]`, `[hesitant]`, `[whispers]`) and natural fillers (`hmm`, `umm`). Needs a free Gemini API key.
- **Native (offline):** uses your OS's built-in speech synthesizer (`say`, `System.Speech`, `spd-say`/`espeak-ng`). No API key, no network.
- **WSL audio routing:** automatically routes audio through Windows when running inside WSL.
- **Opt-in attention nudge:** pass `--beep` to play a soft chime before speaking.

---

## Install the Agent Skill

Speaky follows the open [Agent Skills](https://agentskills.io) standard.

### GitHub CLI (any agent)

Requires [GitHub CLI v2.90+](https://cli.github.com/).

```bash
# Interactive
gh skill install mustafaakben/speaky

# Or specify agent and scope directly
gh skill install mustafaakben/speaky --agent claude-code --scope user
gh skill install mustafaakben/speaky --agent codex --scope user
gh skill install mustafaakben/speaky --agent cursor --scope user
```

### Manual clone

```bash
# Universal (.agents/skills)
git clone https://github.com/mustafaakben/speaky.git ~/.agents/skills/speaky

# Claude Code
git clone https://github.com/mustafaakben/speaky.git ~/.claude/skills/speaky

# OpenAI Codex
git clone https://github.com/mustafaakben/speaky.git ~/.codex/skills/speaky

# Gemini CLI
git clone https://github.com/mustafaakben/speaky.git ~/.gemini/skills/speaky
```

### Claude.ai (web)

1. Go to **Customize > Skills**
2. Click **+** → **Create skill** → **Upload a skill**
3. Upload this repo as a ZIP file and toggle it on

---

## Install the Desktop App *(macOS & Windows)*

Both installers create an isolated `.venv` inside the repo (no global Python changes needed) and set up a native launcher.

**macOS:**
```bash
./app/install.sh
# Add your GEMINI_API_KEY to .env, then launch:
open app/Speaky.app
```
*(Tip: drag `app/Speaky.app` to your Dock for one-click access. For `Control+Shift+R` select-to-speak, allow **Speaky** under **System Settings → Privacy & Security → Accessibility**.)*

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy Bypass -File app\install.ps1
# Add your GEMINI_API_KEY to .env, then launch "Speaky" from your Start menu
```

**Conda / `uv` / `pyproject.toml` (optional):**
```bash
conda env create -f environment.yml && conda activate speaky   # Conda
# or: uv pip install -e ".[app]"                                # uv / pip
```

Get a free Gemini API key at <https://aistudio.google.com/apikey>. See [app/README.md](app/README.md) for all controls, hotkeys, and HTTP API endpoints.

---

## Install CLI-only *(Linux, WSL, or no desktop app)*

```bash
# Premium mode (Gemini TTS)
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY
```

**Native offline mode needs no extra install** on macOS and Windows. On Linux:

```bash
sudo apt install speech-dispatcher    # provides spd-say (or: sudo apt install espeak-ng)
```

---

## Usage

### Desktop App HTTP API

```bash
curl -s http://127.0.0.1:8791/speak \
  -H "Content-Type: application/json" \
  -d '{"text": "[excited] Hey — the build is green and deployed!", "mode": "expressive", "from": "Claude Code"}'
```

See [app/README.md](app/README.md) for `/pause`, `/resume`, `/stop`, `/seek`, `/speed`, `/play`, `/history`, and `/status`.

### Standalone Script (`scripts/speak.py`)

```bash
# Auto: premium if GEMINI_API_KEY is set, otherwise native
python scripts/speak.py "[excited] Hey - the build's green and deployed! Ship it!"

# Force native (offline, no key)
python scripts/speak.py "Done with the refactor." --mode native

# Force premium with an emotion cue + optional attention chime
python scripts/speak.py "[relieved] Phew, all the tests pass now." --mode premium --beep

# Pick a voice by vibe, using the free-tier model
python scripts/speak.py "Deploy's done." --voice warm --free

# See all 30 voices and aliases
python scripts/speak.py --list-voices
```

### CLI Options

| Flag | Purpose |
|---|---|
| `--mode auto\|native\|premium` | Engine selection (default `auto`) |
| `--style "..."` | Override the delivery style (premium) |
| `--voice NAME` | Gemini voice or alias: `warm`, `deep`, `energetic`, `bright`, `upbeat`, `friendly`, `gentle`, `firm`, `smooth` (default `Enceladus`) |
| `--list-voices` | Print all 30 voices + aliases and exit |
| `--model NAME` | `flash` (default, most expressive) · `free` (2.5-flash, free tier) · `pro` |
| `--free` | Shortcut for `--model free` |
| `--beep` | Play a soft attention nudge before speaking (off by default) |
| `--no-play` | Generate WAV without playing it (premium) |
| `--out PATH` | Save WAV to a specific path (premium) |

### Environment Variables

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Required for Gemini TTS (app and premium CLI mode) |
| `SPEAKY_VOICE` | Default Gemini voice (default `Enceladus`) |
| `SPEAKY_STYLE` | Default expressive delivery style |
| `SPEAKY_HISTORY` | Custom directory for the desktop app's `.json` / `.mp3` history (default `./history`) |
| `SPEAKY_PYTHON` | Optional Python path override for `Speaky.app` and `windows-shortcut.ps1` |

---

## Emotional voice

Premium/expressive mode doesn't just read text — it **acts**. Put an emotion cue in square brackets and the Gemini voice delivers the line with genuine feeling:

```bash
python scripts/speak.py "[excited] Hey - the build's green and everything deployed clean!" --mode premium
python scripts/speak.py "[sheepish] So, umm... I broke the migration. Give me five to fix it." --mode premium
python scripts/speak.py "[hesitant] The tests pass, but hmm, I'm not sure about that edge case." --mode premium
```

| Situation | Tag it like |
|---|---|
| Task done, went great | `[excited]` `[proud]` `[relieved]` |
| Something broke / stuck | `[worried]` `[frustrated]` `[sheepish]` |
| Made a mistake | `[guilty]` `[apologetic]` |
| Unsure, needs a decision | `[hesitant]` `[thoughtful]` |
| Long grind finally over | `[tired]` `[relieved]` |

Gemini 3.1 Flash also understands 200+ inline cues:
- **Actions:** `[whispers]` `[laughs]` `[sighs]` `[gasp]` `[shouting]` `[sarcastic]`
- **Pacing:** `[slow]` `[fast]` `[extremely fast]`
- **Pauses:** `[short pause]` `[medium pause]` `[long pause]`

> **All tags are Gemini-only.** Native OS voices strip `[...]` tags automatically so you never hear "bracket excited" read aloud.

---

## How the CLI fallback works across platforms

| Concern | Windows | macOS | Linux | WSL |
|---|---|---|---|---|
| Native voice | PowerShell `System.Speech` | `say` | `spd-say` → `espeak` | Linux tools, then Windows `System.Speech` |
| WAV playback (premium) | `winsound` | `afplay` | `paplay`/`aplay`/`ffplay` | Linux player, then Windows `SoundPlayer` |
| Attention nudge (`--beep`) | `winsound.Beep` | synthesized tone | synthesized tone | same playback path as WAV audio |

All Gemini audio is invisibly watermarked with [SynthID](https://deepmind.google/technologies/synthid/).

---

## Troubleshooting

- **Desktop app won't start:** check `~/Library/Logs/Speaky.log` (macOS) or `%LOCALAPPDATA%\Speaky\Speaky.log` (Windows). Make sure `GEMINI_API_KEY` is set in `.env` and you ran `./app/install.sh` or `app\install.ps1`.
- **`Control+Shift+R` on macOS reads old clipboard instead of selected text:** grant Accessibility access to **Speaky** (`app/Speaky.app`) in **System Settings → Privacy & Security → Accessibility**, then quit and reopen Speaky.
- **"No native speech synthesizer found" (Linux):** install `speech-dispatcher` or `espeak-ng`.
- **"No audio player found" (Linux, premium):** install `pulseaudio-utils` (`paplay`), `alsa-utils` (`aplay`), or `ffmpeg` (`ffplay`).
- **`ImportError: cannot import name 'genai' from 'google'`:** Speaky uses `google-genai` (the current Google SDK), not legacy `google-generativeai`.
- **Running under WSL:** `scripts/speak.py` detects WSL automatically and routes playback through Windows.

---

## Citation

If you use Speaky in your work, please cite it:

**APA**

> Akben, M. (2026). *Speaky: A voice-notification skill for AI coding agents* [Computer software]. GitHub. https://github.com/mustafaakben/speaky

**BibTeX**

```bibtex
@software{akben_speaky_2026,
  author  = {Akben, Mustafa},
  title   = {Speaky: A voice-notification skill for AI coding agents},
  year    = {2026},
  url     = {https://github.com/mustafaakben/speaky},
  version = {2.0.0}
}
```

Maintained by **Mustafa Akben, PhD** — Assistant Professor of Management & Director of AI Integration.

---

## License

Released under the [MIT License](LICENSE).
