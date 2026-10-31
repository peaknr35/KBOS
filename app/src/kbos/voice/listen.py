"""`kbos listen` (M48): a wake word on this PC. Off unless you start it.

It hears only the wake phrase (openWakeWord, on this PC). After the phrase it records one turn until you pause, sends
it to KBOS (`/api/voice/turn`, channel "wake") and plays the reply. Nothing is written to disk; the dashboard shows
"listening" while it runs (a heartbeat every 20 s). Say the wake phrase then "stop" to stop it talking; Ctrl+C ends it.
Needs `pip install "kbos[wake]"` (openwakeword, sounddevice) and, to hear and speak, `kbos[voice]` in KBOS itself.
"""

from __future__ import annotations

import base64
import io
import time
import wave

RATE = 16000
CHUNK = 1280                     # 80 ms at 16 kHz: what openWakeWord reads per step


def wav_bytes(samples, rate: int = RATE) -> bytes:
    """int16 mono samples → a WAV in memory."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(samples))
    return buf.getvalue()


class Segmenter:
    """Ends a spoken turn: after some speech, `quiet_ms` of silence; never longer than `max_s`."""

    def __init__(self, loud: float = 500.0, quiet_ms: int = 1200, max_s: float = 15.0, chunk_ms: int = 80):
        self.loud, self.quiet_chunks, self.max_chunks = loud, quiet_ms // chunk_ms, int(max_s * 1000 // chunk_ms)
        self.heard, self.quiet, self.n = False, 0, 0

    def feed(self, rms: float) -> bool:
        """True when the turn is over."""
        self.n += 1
        if rms >= self.loud:
            self.heard, self.quiet = True, 0
        elif self.heard:
            self.quiet += 1
        return self.n >= self.max_chunks or (self.heard and self.quiet >= self.quiet_chunks)


def _rms(chunk) -> float:
    import numpy as np
    a = np.frombuffer(chunk, dtype=np.int16).astype("float32")
    return float(np.sqrt(np.mean(a * a))) if a.size else 0.0


def run(url: str, token: str, phrase: str, threshold: float = 0.5, say=print) -> None:
    try:
        import numpy as np
        import sounddevice as sd
        from openwakeword.model import Model
    except ImportError:
        raise SystemExit('kbos listen needs: pip install "kbos[wake]"') from None
    import httpx
    try:
        model = Model(wakeword_models=[phrase])
    except Exception:  # noqa: BLE001 - the pretrained models aren't on this PC yet
        from openwakeword.utils import download_models
        say("Getting the wake-word models once (from openWakeWord's GitHub)…")
        download_models()
        model = Model(wakeword_models=[phrase])
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    client = httpx.Client(base_url=url.rstrip("/"), headers=headers, timeout=600)
    beat = 0.0
    say(f"Listening for “{phrase.replace('_', ' ')}” (Ctrl+C to stop). Nothing is recorded until you say it.")
    with sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=CHUNK) as mic:
        while True:
            if time.monotonic() - beat > 20:
                try:
                    client.post("/api/voice/listening", json={"on": True})
                except httpx.HTTPError:
                    pass
                beat = time.monotonic()
            chunk, _ = mic.read(CHUNK)
            scores = model.predict(np.frombuffer(chunk, dtype=np.int16))
            if max(scores.values() or [0]) < threshold:
                continue
            model.reset()
            say("…")
            seg, frames = Segmenter(), []
            while True:
                c, _ = mic.read(CHUNK)
                frames.append(bytes(c))
                if seg.feed(_rms(c)):
                    break
            if not seg.heard:
                continue
            try:
                r = client.post("/api/voice/turn", files={"audio": ("turn.wav", wav_bytes(b"".join(frames)), "audio/wav")},
                                data={"channel": "wake"})
                r.raise_for_status()
                out = r.json()
            except httpx.HTTPError as exc:
                say(f"KBOS didn't answer: {exc}")
                continue
            say(f"You: {out.get('transcript')}\nKBOS: {out.get('reply')}")
            if out.get("audio"):
                _play(base64.b64decode(out["audio"]))
            task = out.get("task")
            if task and task.get("kind") == "answer":
                client.post("/api/voice/played", json={"task_id": task["id"], "version": task["version"]})


def _play(wav: bytes) -> None:
    import numpy as np
    import sounddevice as sd
    with wave.open(io.BytesIO(wav)) as w:
        rate, data = w.getframerate(), w.readframes(w.getnframes())
        width = w.getsampwidth()
    a = np.frombuffer(data, dtype=np.int16 if width == 2 else np.float32)
    sd.play(a, rate)
    sd.wait()
