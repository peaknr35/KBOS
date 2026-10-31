"""Token counts (M39): exact when the Rust-backed tokenizer is here, the old estimate otherwise.

KBOS used to guess tokens as characters ÷ 4. With tiktoken installed (`kbos[tokens]`) and its encoding file cached in
data/cache/tiktoken, `count()` returns real o200k_base counts: OpenAI's tokenizer, exact for OpenAI models and close
for Claude, Kimi or Gemini (each has its own). Provider-reported usage stays the authority wherever it exists.

`count()` never downloads anything: the encoding is fetched only by `kbos tokens fetch`, which privacy level `local`
refuses unless you say so. Evidence budgets stay character-based on purpose, so retrieval doesn't shift.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

ENCODING = "o200k_base"
ENCODING_URL = "https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken"
_state: dict = {"cache_dir": None, "enc": None, "tried": False}


def configure(cache_dir: str | Path) -> None:
    """Where the encoding file lives (data/cache/tiktoken). Called when Services start; resets the loaded encoder."""
    d = Path(cache_dir)
    if _state["cache_dir"] != d:
        _state.update(cache_dir=d, enc=None, tried=False)


def cache_file() -> Path | None:
    d = _state["cache_dir"]
    return d / hashlib.sha1(ENCODING_URL.encode()).hexdigest() if d else None   # tiktoken's own cache key


def available() -> bool:
    """tiktoken is installed (whether or not its encoding has been fetched)."""
    try:
        import tiktoken  # noqa: F401
        return True
    except ImportError:
        return False


def _encoder():
    if _state["enc"] is not None or _state["tried"]:
        return _state["enc"]
    _state["tried"] = True
    f = cache_file()
    if not (f and f.is_file() and available()):
        return None                                   # not fetched: never download from here
    os.environ["TIKTOKEN_CACHE_DIR"] = str(f.parent)
    try:
        import tiktoken
        _state["enc"] = tiktoken.get_encoding(ENCODING)
    except Exception:  # noqa: BLE001 - a broken cache file: keep estimating
        _state["enc"] = None
    return _state["enc"]


def exact() -> bool:
    """True when counts are real tokenizer counts, False when they are the ÷4 estimate."""
    return _encoder() is not None


def estimate(text: str) -> int:
    return (len(text or "") + 3) // 4


def count(text: str) -> int:
    if not text:
        return 0
    enc = _encoder()
    if enc is None:
        return estimate(text)
    return len(enc.encode(text, disallowed_special=()))


def fetch() -> Path:
    """Download the encoding once into the cache folder (kbos tokens fetch). Needs the network."""
    if not available():
        raise RuntimeError("tiktoken isn't installed: pip install 'kbos[tokens]'")
    f = cache_file()
    if f is None:
        raise RuntimeError("the token cache folder isn't configured")
    f.parent.mkdir(parents=True, exist_ok=True)
    os.environ["TIKTOKEN_CACHE_DIR"] = str(f.parent)
    import tiktoken
    tiktoken.get_encoding(ENCODING)                   # downloads into TIKTOKEN_CACHE_DIR, checks the file's hash
    _state.update(enc=None, tried=False)
    if not f.is_file():
        raise RuntimeError(f"the encoding didn't land in {f.parent}")
    return f


def status() -> dict:
    return {"installed": available(), "fetched": bool(cache_file() and cache_file().is_file()), "exact": exact(),
            "encoding": ENCODING, "cache_dir": str(_state["cache_dir"] or "")}
