"""Voice notes on Telegram (M48): send your KBOS bot a voice note from your own chat; it's heard on this PC
(faster-whisper), handled as one ledger turn like the dashboard mic, and answered as text, plus a voice note when
Kokoro and ffmpeg are installed. Only your own chat is read (notify.handle checks that before calling this)."""

from __future__ import annotations

import logging

log = logging.getLogger("kbos.voice")


def voice_note(svc, tg, msg: dict) -> str:
    from ..board import _run_sync
    from . import speech
    from .turn import turn
    v = svc.settings.voice
    if not (v.on and v.telegram):
        return "ignored: voice notes are off"
    media = msg.get("voice") or msg.get("audio") or {}
    if not media.get("file_id"):
        return "ignored: no audio"
    reply_to = msg.get("message_id")
    try:
        audio = tg.download(media["file_id"])
        text = speech.transcribe(svc, audio, ".ogg")
    except speech.SpeechUnavailable as exc:
        tg.send_message(f"I can't hear voice notes yet: {exc}", reply_to=reply_to)
        return "failed: no local speech"
    except Exception as exc:  # noqa: BLE001 - a download or decode problem: say so, don't go silent
        tg.send_message(f"I couldn't hear that voice note ({str(exc)[:120]}).", reply_to=reply_to)
        return f"failed: {exc}"
    if not text:
        tg.send_message("I didn't catch anything in that voice note.", reply_to=reply_to)
        return "voice: empty"
    out = _run_sync(turn(svc, text, "telegram"), timeout=600)
    if out["op"] == "stop":
        return "voice: stop"
    tg.send_message(f"🎙 {text}\n\n{out['reply'] or 'OK.'}", reply_to=reply_to)
    wav = speech.synthesize(svc, out["speak"]) if out["speak"] else None
    ogg = speech.to_ogg_opus(wav) if wav else None
    if ogg:
        try:
            tg.send_voice(ogg, reply_to=reply_to)
        except Exception as exc:  # noqa: BLE001 - the text reply already went
            log.warning("voice note reply failed: %s", exc)
    task = out.get("task")
    if task and task["kind"] == "answer":       # the reply went out in full: that's the receipt for a voice note
        from . import ledger as L
        L.played(svc.db.conn, task["id"], task["version"])
    return f"voice: {out['op']}"
