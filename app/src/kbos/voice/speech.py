"""Local speech (M48): faster-whisper hears, Kokoro speaks. Both run on this PC, cost nothing and send nothing out.

They come with `pip install "kbos[voice]"` (the backends OpenJarvis uses too). Without them KBOS still talks: the
dashboard falls back to the browser's own speech, and `available()` says what's missing (kbos doctor shows it).
Audio is decoded from whatever the browser or Telegram sends (webm/opus, ogg, wav) and never kept unless
[voice] keep_audio is on.
"""

from __future__ import annotations

import io
import logging
import tempfile
import threading
from pathlib import Path

log = logging.getLogger("kbos.voice")
_LOCK = threading.Lock()
_STT: dict = {}
_TTS: dict = {}
MAX_AUDIO_BYTES = 20_000_000


class SpeechUnavailable(RuntimeError):
    pass


def available() -> dict:
    out = {}
    for name, mod in (("stt", "faster_whisper"), ("tts", "kokoro")):
        try:
            __import__(mod)
            out[name] = True
        except Exception:  # noqa: BLE001 - not installed, or a broken native dependency
            out[name] = False
    out["install"] = "" if out["stt"] and out["tts"] else 'pip install "kbos[voice]"  (then restart KBOS)'
    return out


def _whisper(size: str, device: str = "auto"):
    with _LOCK:
        if size not in _STT or device == "cpu":
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise SpeechUnavailable('speech recognition needs: pip install "kbos[voice]"') from exc
            _STT[size] = WhisperModel(size, device=device, compute_type="int8")
        return _STT[size]


def _gpu_missing(exc: Exception) -> bool:
    """A GPU is found but its CUDA libraries aren't installed: the failure only shows on first use."""
    return any(w in str(exc).lower() for w in ("cublas", "cudnn", "cuda"))


def _no_downloads(svc) -> None:
    """Under privacy "local" (M68) models load from this PC's cache only: Hugging Face is never asked."""
    from ..privacy import outbound
    if outbound(svc.settings, "models"):
        import os
        os.environ["HF_HUB_OFFLINE"] = "1"


def transcribe(svc, audio: bytes, suffix: str = ".webm") -> str:
    """Speech → text on this PC."""
    if not audio:
        return ""
    _no_downloads(svc)
    if len(audio) > MAX_AUDIO_BYTES:
        raise SpeechUnavailable("that recording is too long (20 MB at most)")
    v = svc.settings.voice
    model = _whisper(v.stt_model)
    folder = Path(svc.settings.data_dir) / ("voice" if v.keep_audio else "tmp")
    folder.mkdir(parents=True, exist_ok=True)
    f = tempfile.NamedTemporaryFile(dir=folder, suffix=suffix, delete=False)
    try:
        f.write(audio)
        f.close()
        try:
            segments, _info = model.transcribe(f.name, language=v.language or None, vad_filter=True)
            return " ".join(s.text.strip() for s in segments).strip()
        except RuntimeError as exc:
            if not _gpu_missing(exc):
                raise
            model = _whisper(v.stt_model, device="cpu")      # GPU without CUDA libraries: the CPU from now on
            segments, _info = model.transcribe(f.name, language=v.language or None, vad_filter=True)
            return " ".join(s.text.strip() for s in segments).strip()
    finally:
        if not v.keep_audio:
            Path(f.name).unlink(missing_ok=True)


def _kokoro(lang: str):
    with _LOCK:
        if lang not in _TTS:
            try:
                from kokoro import KPipeline
            except ImportError as exc:
                raise SpeechUnavailable('speaking needs: pip install "kbos[voice]"') from exc
            _TTS[lang] = KPipeline(lang_code=lang)
        return _TTS[lang]


def synthesize(svc, text: str) -> bytes | None:
    """Text → a WAV on this PC, or None when Kokoro isn't installed (the dashboard then uses the browser's voice)."""
    text = (text or "").strip()
    if not text:
        return None
    _no_downloads(svc)
    voice = svc.settings.voice.tts_voice or "af_heart"
    try:
        import numpy as np
        import soundfile as sf
        pipe = _kokoro(voice[0])                       # Kokoro's voice ids start with their language code
        chunks = [audio for _g, _p, audio in pipe(text, voice=voice)]
    except SpeechUnavailable:
        return None
    except Exception as exc:  # noqa: BLE001 - a voice problem must not lose the answer (it's on screen)
        log.warning("speaking failed: %s", exc)
        return None
    if not chunks:
        return None
    buf = io.BytesIO()
    sf.write(buf, np.concatenate([np.asarray(c, dtype="float32") for c in chunks]), 24000, format="WAV")
    return buf.getvalue()


def to_ogg_opus(wav: bytes) -> bytes | None:
    """Telegram plays voice notes as OGG/Opus: convert with ffmpeg when it's installed, else None (text only)."""
    import shutil
    import subprocess
    exe = shutil.which("ffmpeg")
    if not exe or not wav:
        return None
    try:
        p = subprocess.run([exe, "-loglevel", "error", "-i", "pipe:0", "-c:a", "libopus", "-b:a", "32k", "-f", "ogg", "pipe:1"],
                           input=wav, capture_output=True, timeout=60, check=True)
        return p.stdout or None
    except (subprocess.SubprocessError, OSError) as exc:
        log.warning("voice note conversion failed: %s", exc)
        return None
