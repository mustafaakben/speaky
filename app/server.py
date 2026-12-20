"""Speaky app server: a warm daemon that streams Gemini speech to the speakers.

It stays loaded, so a request skips Python startup, and it plays the audio
while Gemini is still generating it instead of waiting for the whole clip.

Run it alone (the orb starts it for you):
    python app/server.py

A text that arrives while another is spoken waits for its turn. Every text is
kept in the history folder, as words (.json) and as sound (.mp3), so it can be
played again.

API - JSON over http://127.0.0.1:8791
    POST /speak    {"text": "...", "mode": "fast|expressive", "voice": "warm", "style": "...",
                    "from": "Claude Code"}
    POST /pause    POST /resume
    POST /stop     end this text; the next one that waits starts
    POST /play     {"id": "..."}        speak a text from the history again, now
    GET  /history  -> {"messages": [{"id", "text", "from", "time", "state", "error"}]}, oldest first;
                       state is waiting, playing, played or failed
    POST /warm     open the connection to Gemini ahead of a text
    POST /seek     {"seconds": 12.5}    move within the audio that has arrived
    POST /speed    {"speed": 1.25}      0.5 to 2; kept for the next texts too
    GET  /status   -> {"state": "idle|loading|speaking|paused", "progress": 0..1,
                       "position": 3.2, "loaded": 8.1, "duration": 9.6, "speed": 1,
                       "error": "...", "first_audio_ms": 850, "waiting": 2, "version": 17}
                       version changes whenever the history does
"""

import json
import math
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import numpy as np
import sounddevice as sd
import soundfile as sf
from google import genai
from google.genai import errors, types

from stretch import HOP, SEARCH, WINDOW, next_block

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR.parent / "scripts"))
import speak as speaky  # noqa: E402  the original script: voices, style, prompt, .env

HOST, PORT = "127.0.0.1", 8791
DEFAULT_MODE = "fast"
MODELS = {
    # ~0.4 s to first sound. Reads the text and [emotion] tags; it would read a
    # style note aloud, so it gets the plain text only.
    "fast": "gemini-3.8-flash-lite-tts",
    # ~0.7 s to first sound. Follows Speaky's director's-note style.
    "expressive": speaky.DEFAULT_MODEL,
}
SAMPLE_RATE = 24000                    # Gemini TTS sends 16-bit mono PCM at 24 kHz
MIN_SPEED, MAX_SPEED = 0.5, 2
SEGMENT_CHARS = 600                    # long text is sent to Gemini in pieces this big
SAMPLES_PER_CHAR = 1600                # rough speech length; only for the progress bar
KEEP_ALIVE = 120                       # seconds the connection to Gemini stays open between texts
# One .json (the words) and one .mp3 (the sound) per text, in a folder per month.
HISTORY_DIR = Path(os.environ.get("SPEAKY_HISTORY") or APP_DIR.parent / "history")
HISTORY_SHOWN = 50                     # texts the orb's history lists
LISTED_CHARS = 300                     # of each text; the list shows one line of it


def split_text(text: str, limit: int = SEGMENT_CHARS) -> list[str]:
    """Cut text into segments of at most `limit` characters.

    Gemini can skip words in a longer piece. Each cut is at the last sentence or
    line end that fits; without one, at the last space; without that, at the limit.
    """
    segments, rest = [], text.strip()
    while len(rest) > limit:
        head = rest[:limit + 1]
        ends = list(re.finditer(r"(?<=[.!?])\s|\n", head)) or list(re.finditer(r"\s", head))
        cut = ends[-1].start() if ends else limit
        segments.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    return segments + [rest] if rest else segments


def explain(exc: Exception) -> str:
    """One plain sentence for the orb instead of Gemini's raw error."""
    if isinstance(exc, httpx.TransportError):
        return "Cannot reach Gemini. Check the internet connection."
    if isinstance(exc, errors.APIError):
        if exc.code == 429:
            return "Gemini's usage limit is reached. Try again later."
        if exc.code >= 500:
            return "Gemini has a problem right now. Try again in a moment."
        return f"Gemini refused the request: {exc.message or exc.status}"
    return str(exc)


def message_file(message: dict, suffix: str) -> Path:
    return HISTORY_DIR / message["id"][:7] / (message["id"] + suffix)


def keep_text(message: dict):
    """Write a message's words to the history. A failure only goes to the log."""
    try:
        path = message_file(message, ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        kept = {key: message[key] for key in ("text", "from", "time", "mode", "voice", "style")}
        path.write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as exc:
        print(f"Could not save the text: {exc!r}", file=sys.stderr, flush=True)


def keep_sound(message: dict, pcm: bytes):
    """Write a message's whole sound to the history. A failure only goes to the log."""
    try:
        samples = np.frombuffer(pcm[:len(pcm) // 2 * 2], np.int16)
        sf.write(message_file(message, ".mp3"), samples, SAMPLE_RATE, format="MP3")
    except Exception as exc:
        print(f"Could not save the sound: {exc!r}", file=sys.stderr, flush=True)


def kept_sound(message: dict) -> bytes | None:
    """A message's sound from the history, or None when it has to be made again."""
    try:
        samples, rate = sf.read(message_file(message, ".mp3"), dtype="int16")
        return samples.tobytes() if rate == SAMPLE_RATE and samples.ndim == 1 else None
    except Exception:
        return None


def kept_messages() -> list[dict]:
    """The newest messages in the history folder, oldest first."""
    messages = []
    for path in sorted(HISTORY_DIR.glob("*/*.json"))[-HISTORY_SHOWN:]:
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
            messages.append({
                "id": path.stem, "text": str(kept["text"]), "from": str(kept.get("from", "")),
                "time": str(kept.get("time", "")), "state": "played",
                "mode": kept["mode"] if kept.get("mode") in MODELS else DEFAULT_MODE,
                "voice": speaky.resolve_voice(kept.get("voice") or speaky.DEFAULT_VOICE),
                "style": kept.get("style") or None,
            })
        except Exception:
            continue                    # not one of ours, or damaged: leave it out
    return sorted(messages, key=lambda message: message["time"])    # names only order to the second


def refresh_audio_devices():
    """Make PortAudio read the audio devices again.

    It reads them once, when it starts. After headphones connect or disconnect,
    this long-running server would keep asking for a device that is gone.
    These two calls are sounddevice's way to re-read the list; they are only
    safe while no stream is open, which Speaker.speakers guarantees.
    """
    sd._terminate()
    sd._initialize()


def output_options() -> dict:
    """Stream settings that keep the wait between a sound and hearing it short.

    The default Windows sound path (MME) holds about 0.18 s of sound before it
    plays, which also delays a pause by that much. WASAPI can hold 0.05 s: two
    and a half of our blocks, so one late block does not leave a gap. It needs
    Windows to convert our 24 kHz to the speakers' own rate.
    macOS is already that quick by default.
    """
    if os.name != "nt":
        return {}
    for api in sd.query_hostapis():
        if "WASAPI" in api["name"] and api["default_output_device"] >= 0:
            return {"device": api["default_output_device"], "latency": 0.04,   # gives a 0.05 s queue
                    "extra_settings": sd.WasapiSettings(auto_convert=True)}
    return {}


class Speaker:
    """Speaks one text at a time: Gemini -> audio in memory -> speakers.

    Texts are messages: {"id", "text", "from", "time", "mode", "voice", "style",
    "state"}. A new one waits while another plays; they are spoken in the order
    they came.
    """

    def __init__(self):
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set. Add it to .env or your environment.")
        # By default the connection closes after 5 idle seconds, and opening a
        # new one adds about 0.06 s to the next text.
        stay_open = {"limits": httpx.Limits(keepalive_expiry=KEEP_ALIVE)}
        self.client = genai.Client(api_key=api_key,
                                   http_options=types.HttpOptions(client_args=stay_open))
        self.lock = threading.Lock()
        self.speakers = threading.Lock()   # held while a job has the audio output open
        self.messages = kept_messages()    # the history, oldest first; the ones that wait are last
        self.current = None         # the message that is playing
        self.version = 0            # changes whenever a message is added or its state changes
        self.arrived = 0.0          # when the newest message came; no two share a millisecond
        self.job = 0                # changes whenever a message starts or ends; old threads then exit
        self.active = False
        self.paused = False
        self.generating = False
        self.audio = bytearray()    # everything received for this text, so playback can go back
        self.position = 0.0         # the next sample to play
        self.expected = 0           # samples, estimated from the text
        self.speed = 1.0            # stays the same from one text to the next
        self.error = ""
        self.started_at = 0.0
        self.first_audio_ms = None

    # -- controls ---------------------------------------------------------- #
    def speak(self, text: str, mode: str = DEFAULT_MODE, voice: str | None = None,
              style: str | None = None, sender: str = "Agent"):
        """Add `text` to the history. It is spoken at once, or after the ones before it."""
        message = {
            "text": text, "from": sender, "mode": mode,
            "voice": speaky.resolve_voice(voice or speaky.DEFAULT_VOICE),
            "style": style or None, "state": "waiting",
        }
        slug = re.sub(r"[^a-z0-9]+", "-", sender.lower()).strip("-") or "agent"
        with self.lock:
            self.arrived = max(time.time(), self.arrived + 0.001)
            now = time.localtime(self.arrived)
            message["time"] = time.strftime("%Y-%m-%dT%H:%M:%S", now) + f".{int(self.arrived % 1 * 1000):03d}"
            # The file name: when it came and who sent it, with a number if that is taken.
            name = first = f"{time.strftime('%Y-%m-%d_%H%M%S', now)}_{slug}"
            number = 1
            while any(other["id"] == name for other in self.messages):
                number += 1
                name = f"{first}-{number}"
            message["id"] = name
            self.messages.append(message)
            self.version += 1
            if not self.active:
                self._next()
        keep_text(message)

    def play(self, message_id: str):
        """Speak a message from the history now. The ones that wait follow it."""
        with self.lock:
            message = next((m for m in self.messages if m["id"] == message_id), None)
            if message is None:
                raise ValueError("no such message")
            if message is self.current and self.active:
                self.position, self.paused = 0.0, False     # it is playing: back to its start
            else:
                message.pop("error", None)
                self._start(message)

    def warm(self):
        """Open the connection to Gemini before a text arrives, so /speak need not wait for it."""
        def open_connection():
            try:
                self.client.models.get(model=MODELS[DEFAULT_MODE])
            except Exception:
                pass   # only a head start; speak() reports a real problem

        threading.Thread(target=open_connection, daemon=True).start()

    def pause(self):
        with self.lock:
            self.paused = self.active

    def resume(self):
        with self.lock:
            self.paused = False

    def stop(self):
        """End the message that is playing. The next one that waits starts."""
        with self.lock:
            if self.active:
                self._end()

    def close(self):
        """End everything and wait until the speakers are free, so the app can exit cleanly."""
        with self.lock:
            if self.active:
                self._end(go_on=False)
        with self.speakers:
            pass

    def seek(self, seconds: float):
        """Continue from this time, as far as the audio has arrived."""
        if not math.isfinite(seconds):
            raise ValueError("seconds must be a normal number")
        with self.lock:
            self.position = min(max(seconds * SAMPLE_RATE, 0.0), float(self._received()))

    def set_speed(self, speed: float):
        """Speak faster or slower from the next block on, at the same pitch."""
        if not MIN_SPEED <= speed <= MAX_SPEED:
            raise ValueError(f"speed must be from {MIN_SPEED} to {MAX_SPEED}")
        with self.lock:
            self.speed = speed

    def status(self) -> dict:
        with self.lock:
            if not self.active:
                state = "idle"
            elif self.paused:
                state = "paused"
            elif self.first_audio_ms is None:
                state = "loading"
            else:
                state = "speaking"
            received = self._received()
            total = max(received, self.expected) if self.generating else received
            position = min(self.position, received)
            return {
                "state": state,
                "progress": round(position / total, 3) if total else 0,
                "position": round(position / SAMPLE_RATE, 2),
                "loaded": round(received / SAMPLE_RATE, 2),
                "duration": round(total / SAMPLE_RATE, 2),
                "speed": self.speed,
                "error": self.error,
                "first_audio_ms": self.first_audio_ms,
                "waiting": sum(message["state"] == "waiting" for message in self.messages),
                "version": self.version,
            }

    def history(self) -> list[dict]:
        """The newest messages for the orb's list, oldest first."""
        with self.lock:
            return [{"id": m["id"], "text": m["text"][:LISTED_CHARS], "from": m["from"], "time": m["time"],
                     "state": m["state"], "error": m.get("error", "")}
                    for m in self.messages[-HISTORY_SHOWN:]]

    # -- the queue; call these with the lock held ---------------------------- #
    def _start(self, message: dict):
        """Make `message` the one that plays, in place of any other."""
        if self.current and self.current["state"] == "playing":
            self.current["state"] = "played"
        self.job += 1
        self.current = message
        message["state"] = "playing"
        self.version += 1
        self.active, self.paused, self.generating = True, False, True
        self.audio.clear()
        self.position = 0.0
        self.expected = len(message["text"]) * SAMPLES_PER_CHAR
        self.error = ""
        self.started_at = time.monotonic()
        self.first_audio_ms = None
        threading.Thread(target=self._generate, args=(self.job, message), daemon=True).start()
        threading.Thread(target=self._play, args=(self.job,), daemon=True).start()

    def _next(self):
        """Start the message that has waited longest, if there is one."""
        waiting = next((m for m in self.messages if m["state"] == "waiting"), None)
        if waiting:
            self._start(waiting)

    def _end(self, go_on: bool = True):
        """The playing message is over. The next one starts, unless the speakers failed."""
        self.job += 1
        self.active = self.paused = self.generating = False
        self.audio.clear()
        if self.current:
            self.current["state"] = "failed" if self.current.get("error") else "played"
        self.current = None
        self.version += 1
        if go_on:
            self._next()

    # -- audio in memory; call these with the lock held ---------------------- #
    def _received(self) -> int:
        """Samples that have arrived."""
        return len(self.audio) // 2

    def _window(self) -> np.ndarray:
        """The samples next_block() needs around the position, with silence past the ends."""
        start = int(self.position) - SEARCH
        before = max(-start, 0)
        first, last = start + before, min(start + WINDOW, self._received())
        samples = np.frombuffer(bytes(self.audio[first * 2:last * 2]), np.int16)
        window = np.zeros(WINDOW)
        window[before:before + len(samples)] = samples
        return window

    # -- worker threads ---------------------------------------------------- #
    def _stream_pcm(self, text: str, mode: str, voice: str, style: str):
        """Yield raw PCM chunks from Gemini as they arrive."""
        config = types.GenerateContentConfig(
            temperature=1,
            response_modalities=["audio"],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                )
            ),
        )
        prompt = text if mode == "fast" else speaky.PROMPT_TEMPLATE.format(style=style, text=text)
        stream = self.client.models.generate_content_stream(
            model=MODELS[mode], contents=prompt, config=config
        )
        for chunk in stream:
            for part in chunk.parts or []:
                if part.inline_data and part.inline_data.data:
                    yield part.inline_data.data

    def _generate(self, job: int, message: dict):
        """Collect a message's audio: from the history if it was spoken before, else from Gemini."""
        try:
            kept = kept_sound(message)
            if kept is not None:
                with self.lock:
                    if job == self.job:
                        self.audio.extend(kept)
                return
            style = message["style"] or speaky.DEFAULT_STYLE
            for segment in split_text(message["text"]):
                for pcm in self._stream_pcm(segment, message["mode"], message["voice"], style):
                    with self.lock:
                        if job != self.job:
                            return                  # stopped or replaced: nothing whole to keep
                        self.audio.extend(pcm)
            with self.lock:
                if job != self.job:
                    return
                if not self.audio:
                    raise RuntimeError("Gemini returned no audio")
                whole = bytes(self.audio)
                self.generating = False             # playback need not wait for the file
            keep_sound(message, whole)
        except Exception as exc:  # shown to the caller through /status
            print(f"Gemini error: {exc!r}", file=sys.stderr, flush=True)   # all of it, for the log
            with self.lock:
                if job == self.job:
                    self.error = message["error"] = explain(exc)
        finally:
            with self.lock:
                if job == self.job:
                    self.generating = False

    def _play(self, job: int):
        """Open the speakers for one job. A failure ends the job with an error."""
        try:
            with self.speakers:                     # the previous job's stream closes first
                if job != self.job:
                    return
                refresh_audio_devices()
                with sd.RawOutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16",
                                        **output_options()) as stream:
                    self._feed(job, stream)
        except Exception as exc:  # shown to the caller through /status
            with self.lock:
                if job == self.job:
                    # The messages that wait stay waiting: they would fail the same way.
                    self.error = self.current["error"] = f"Could not play audio: {exc}"
                    self._end(go_on=False)          # also ends the Gemini thread

    def _feed(self, job: int, stream: sd.RawOutputStream):
        """Feed the speakers block by block until the job ends or is replaced."""
        tail = None
        while True:
            window = None
            with self.lock:
                if job != self.job:
                    return                          # stopped or replaced: cut the sound now
                left = self._received() - self.position
                if not self.paused:
                    if left <= 0 and not self.generating:
                        self._end()                 # everything was played; the next one may start
                        break
                    if left >= WINDOW or not self.generating:
                        window = self._window()
                        self.position += HOP * self.speed
                        if self.first_audio_ms is None:
                            self.first_audio_ms = round((time.monotonic() - self.started_at) * 1000)
            if window is None:
                time.sleep(0.01)                    # paused, or waiting for Gemini
                continue
            block, tail = next_block(window, tail)
            stream.write(np.rint(block).astype(np.int16).tobytes())
        stream.stop()                               # let the last audio play out before closing


class Handler(BaseHTTPRequestHandler):
    """Tiny JSON API plus the orb page. `speaker` is set by make_server()."""

    speaker: Speaker

    def do_GET(self):
        if not self._local():
            return
        if self.path == "/status":
            self._send_json(self.speaker.status())
        elif self.path == "/history":
            self._send_json({"messages": self.speaker.history()})
        elif self.path == "/":
            self._send(200, "text/html; charset=utf-8", (APP_DIR / "orb.html").read_bytes())
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        if not self._local():
            return
        # Requiring JSON keeps web pages in a browser from driving the speaker.
        if self.headers.get_content_type() != "application/json":    # "; charset=utf-8" may follow
            return self._send_json({"error": "send Content-Type: application/json"}, 415)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("the body must be a JSON object")
            found = self._act(body)
        except (KeyError, TypeError, ValueError) as exc:
            return self._send_json({"error": f"bad request: {exc}"}, 400)
        if not found:
            return self._send_json({"error": "not found"}, 404)
        self._send_json(self.speaker.status())

    def _act(self, body: dict) -> bool:
        """Do what the path asks. False means there is no such path."""
        actions = {"/pause": self.speaker.pause, "/resume": self.speaker.resume,
                   "/stop": self.speaker.stop, "/warm": self.speaker.warm}
        if self.path == "/speak":
            self._speak(body)
        elif self.path == "/play":
            self.speaker.play(str(body["id"]))
        elif self.path == "/seek":
            self.speaker.seek(float(body["seconds"]))
        elif self.path == "/speed":
            self.speaker.set_speed(float(body["speed"]))
        elif self.path in actions:
            actions[self.path]()
        else:
            return False
        return True

    def _speak(self, body: dict):
        body = {key: value for key, value in body.items() if value is not None}   # null: not given
        for key in ("text", "mode", "voice", "style", "from"):
            if not isinstance(body.get(key, ""), str):
                raise ValueError(f"{key} must be a string")
        text = body.get("text", "").strip()
        mode = body.get("mode", DEFAULT_MODE)
        sender = body.get("from", "").strip()[:40] or "Agent"
        if not text:
            raise ValueError("text is empty")
        if mode not in MODELS:
            raise ValueError(f"mode must be one of {list(MODELS)}")
        self.speaker.speak(text, mode, body.get("voice"), body.get("style"), sender)

    def _local(self) -> bool:
        """Only answer requests addressed to this machine by its local name."""
        if self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
            return True
        self._send_json({"error": "forbidden"}, 403)
        return False

    def _send_json(self, data: dict, code: int = 200):
        self._send(code, "application/json", json.dumps(data).encode())

    def _send(self, code: int, content_type: str, payload: bytes):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        """Silenced on purpose: the orb polls /status several times a second."""


class Server(ThreadingHTTPServer):
    # On Windows this option would let a second copy of Speaky share the port.
    allow_reuse_address = os.name != "nt"


def make_server() -> Server:
    Handler.speaker = Speaker()
    return Server((HOST, PORT), Handler)


if __name__ == "__main__":
    print(f"Speaky server on http://{HOST}:{PORT}")
    make_server().serve_forever()
