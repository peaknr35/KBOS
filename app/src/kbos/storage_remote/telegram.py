"""Minimal Telegram Bot API client: sendDocument, getFile + download, deleteMessage. Rate-limited, retried.

The bot token is part of every URL, so errors raised here never include the URL or the token.
Limits that shape the design: bots download at most 20 MB per file (hence 19 MiB chunks) and should post at most
~20 messages a minute to one channel (hence `send_interval` = 3 s between sends).
"""

from __future__ import annotations

import time
from typing import Callable

import httpx

API = "https://api.telegram.org"


class TelegramError(Exception):
    pass


class Throttle:
    """At most one call per `interval` seconds."""

    def __init__(self, interval: float, sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic):
        self.interval, self.sleep, self.clock = interval, sleep, clock
        self._last = float("-inf")

    def wait(self) -> None:
        gap = self.interval - (self.clock() - self._last)
        if gap > 0:
            self.sleep(gap)
        self._last = self.clock()


class TelegramClient:
    def __init__(self, token: str, channel_id: str, transport: httpx.BaseTransport | None = None,
                 send_interval: float = 3.0, read_interval: float = 0.3, retries: int = 5, backoff: float = 2.0,
                 sleep: Callable[[float], None] = time.sleep, timeout: float = 120.0):
        self._token, self.channel_id = token, channel_id
        self._http = httpx.Client(transport=transport, timeout=timeout)
        self._send, self._read = Throttle(send_interval, sleep), Throttle(read_interval, sleep)
        self.retries, self.backoff, self.sleep = retries, backoff, sleep

    def close(self) -> None:
        self._http.close()

    # ------------------------------------------------------------ transport
    def _request(self, method: str, url: str, throttle: Throttle, what: str, **kw) -> httpx.Response:
        """Retry 429 (honouring retry_after), 5xx and network errors with exponential backoff."""
        last = ""
        for attempt in range(self.retries):
            throttle.wait()
            try:
                r = self._http.request(method, url, **kw)
            except httpx.HTTPError as exc:
                last = f"network error ({type(exc).__name__})"
            else:
                if r.status_code == 429:
                    try:
                        wait = float(r.json().get("parameters", {}).get("retry_after", 0))
                    except ValueError:
                        wait = 0.0
                    self.sleep(max(wait, self.backoff ** attempt))
                    last = "rate limited (429)"
                    continue
                if r.status_code < 500:
                    return r
                last = f"server error {r.status_code}"
            self.sleep(self.backoff ** attempt)
        raise TelegramError(f"Telegram {what} failed after {self.retries} attempts: {last}")

    def _call(self, name: str, throttle: Throttle, **kw) -> dict:
        r = self._request("POST", f"{API}/bot{self._token}/{name}", throttle, name, **kw)
        try:
            body = r.json()
        except ValueError:
            raise TelegramError(f"Telegram {name}: unreadable reply (HTTP {r.status_code})") from None
        if not body.get("ok"):
            raise TelegramError(f"Telegram {name}: {body.get('description') or 'HTTP ' + str(r.status_code)}")
        return body["result"]

    # ------------------------------------------------------------ messages (notify/: alerts and replies, M27)
    def send_message(self, text: str, buttons: list[list[dict]] | None = None, chat: str = "",
                     reply_to: int | None = None) -> int:
        """Send a message (optionally with inline buttons); returns its message id. Plain text: no parse mode, so
        nothing in a run's goal can turn into markup or links."""
        payload = {"chat_id": chat or self.channel_id, "text": text[:4000], "disable_web_page_preview": True}
        if buttons:
            payload["reply_markup"] = {"inline_keyboard": buttons}
        if reply_to:
            payload["reply_parameters"] = {"message_id": reply_to, "allow_sending_without_reply": True}
        return int(self._call("sendMessage", self._send, json=payload)["message_id"])

    def edit_message(self, message_id: int, text: str, chat: str = "") -> bool:
        """Replace a message's text and drop its buttons (an alert that's been dealt with)."""
        try:
            self._call("editMessageText", self._send, json={"chat_id": chat or self.channel_id, "message_id": message_id,
                                                             "text": text[:4000], "disable_web_page_preview": True})
            return True
        except TelegramError:
            return False

    def answer_callback(self, callback_id: str, text: str = "") -> None:
        try:
            self._call("answerCallbackQuery", self._read, json={"callback_query_id": callback_id, "text": text[:190]})
        except TelegramError:
            pass

    def get_updates(self, offset: int = 0, timeout: int = 25) -> list[dict]:
        """Long-poll for button presses and replies (no webhook, so nothing on this PC is exposed)."""
        return self._call("getUpdates", self._read, json={"offset": offset, "timeout": timeout,
                                                          "allowed_updates": ["message", "callback_query"]})

    # ------------------------------------------------------------ API
    def send_document(self, data: bytes, filename: str, caption: str = "") -> tuple[int, str]:
        """Post a file to the channel. Returns (message_id, file_id)."""
        res = self._call("sendDocument", self._send,
                         data={"chat_id": self.channel_id, "caption": caption[:1000], "disable_notification": "true"},
                         files={"document": (filename, data, "application/octet-stream")})
        doc = res.get("document") or {}
        if not doc.get("file_id"):
            raise TelegramError("Telegram sendDocument: reply has no document")
        return int(res["message_id"]), doc["file_id"]

    def send_voice(self, ogg_opus: bytes, caption: str = "", reply_to: int | None = None) -> int:
        """A voice note (OGG/Opus) to your chat (M48: KBOS answers a voice note out loud)."""
        data = {"chat_id": self.channel_id, "caption": caption[:1000]}
        if reply_to:
            data["reply_to_message_id"] = str(reply_to)
        res = self._call("sendVoice", self._send, data=data, files={"voice": ("kbos.ogg", ogg_opus, "audio/ogg")})
        return int(res["message_id"])

    def download(self, file_id: str) -> bytes:
        info = self._call("getFile", self._read, data={"file_id": file_id})
        path = info.get("file_path")
        if not path:
            raise TelegramError("Telegram getFile: no file_path (file too big for the Bot API?)")
        r = self._request("GET", f"{API}/file/bot{self._token}/{path}", self._read, "download")
        if r.status_code != 200:
            raise TelegramError(f"Telegram download: HTTP {r.status_code}")
        return r.content

    def pin(self, message_id: int) -> bool:
        try:
            return bool(self._call("pinChatMessage", self._send, data={"chat_id": self.channel_id, "message_id": message_id,
                                                                       "disable_notification": "true"}))
        except TelegramError:
            return False                  # needs the admin right to pin (channels: "Edit messages")

    def pinned_document(self) -> str | None:
        """file_id of the document in the channel's pinned message, if any."""
        chat = self._call("getChat", self._read, data={"chat_id": self.channel_id})
        return ((chat.get("pinned_message") or {}).get("document") or {}).get("file_id")

    def delete_message(self, message_id: int) -> bool:
        try:
            return bool(self._call("deleteMessage", self._send, data={"chat_id": self.channel_id, "message_id": message_id}))
        except TelegramError:
            return False                  # bots can't delete messages older than 48 h in some chats; the index still drops it
