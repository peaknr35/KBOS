# Telegram storage (M15)

KBOS can keep encrypted copies of your files in a **private Telegram channel** that only you and your bot are in:
finished research runs are archived automatically, the database is snapshotted every night (newest 30 kept), and local
copies of archived runs older than 7 days are removed to free disk — opening one of their artifacts brings the run
back transparently. You can also upload any file from the **Files** screen or `kbos store upload <path>`.

Everything is encrypted on your machine before it leaves (AES-256-GCM, one random nonce per 19 MiB chunk). Telegram
only ever sees ciphertext and captions like `kbos rf_1a2b3c 1/3`.

It is **off** until all three variables below are in `.env`. While off, KBOS makes no Telegram calls and runs no
storage jobs.

## Setup (about 5 minutes)

1. **Create a bot.** In Telegram, open **@BotFather** → `/newbot` → pick a name and a username. BotFather replies with
   a token like `123456789:AA…`. Put it in `.env` as `TELEGRAM_BOT_TOKEN=…`.
2. **Create a private channel.** New Channel → give it a name → **Private**. Don't invite anyone.
3. **Add the bot as an admin** of the channel (Channel → Administrators → Add Admin → search your bot's username) with
   the **Post messages**, **Edit messages** (needed to pin the recovery manifest) and **Delete messages** rights.
4. **Find the channel id.** Post any message in the channel, then forward it to **@userinfobot** (or
   **@getidsbot**); it shows the channel id, a negative number starting with `-100`. Put it in `.env` as
   `TELEGRAM_CHANNEL_ID=-100…`. (A public channel's `@username` also works, but keep the channel private.)
5. **Make the encryption key.** Run `kbos store init --write`. It writes a new `KBOS_STORAGE_KEY` into `.env` without
   showing it. (Plain `kbos store init` prints the line for you to paste instead.) If a key is already set, `init`
   keeps it and never shows it.
6. Restart KBOS (`kbos up --restart`) and check with `kbos store status` (`"enabled": true`).

## Back up `KBOS_STORAGE_KEY` or lose the files

The key is the only way to decrypt what's in the channel. It lives only in your `.env` — KBOS never stores it
anywhere else and never sends it to Telegram. **If you lose `.env`, every stored file is unreadable, for ever.** Copy the
key into your password manager (or print it and keep it somewhere safe) right after `kbos store init`.

**Disaster recovery.** The index of what's where (`remote_files` in `data/kbos.sqlite`) is inside every nightly
snapshot, and after each snapshot KBOS pins a small encrypted *manifest* in the channel that points at it. On a new
machine (or after losing `data/`): install KBOS, put the same three variables in `.env`, run `kbos store recover`,
stop KBOS, and replace `data/kbos.sqlite` with the recovered file. Everything else — archived runs, uploads — can then
be restored from the Files screen or `kbos store restore <id>`.

## Commands

| | |
|---|---|
| `kbos store init` | generate a key (prints it once) and list what's still missing |
| `kbos store status` | enabled? what's missing, how many files/bytes per kind, the last 10 stored |
| `kbos store upload <path>` | store one file (a Job in the dashboard) |
| `kbos store restore <id> [--out PATH]` | get a file back (sha256-checked); runs go back to `data/runs/<id>/` |
| `kbos store backup` | database snapshot now |
| `kbos store sync` | archive finished runs + evict old local copies now |
| `kbos store recover [--out PATH]` | no database? restore the newest snapshot from the pinned manifest |

API: `GET /api/files` (status + list), `POST /api/files` (multipart upload), `GET /api/files/{id}` (download),
`POST /api/files/backup`. The automatic pass runs every 10 minutes inside `kbos up`; the DB snapshot is taken once a
day after 3:00 AM.

## Limits and caveats

- **Telegram's Terms of Service.** Telegram is a messaging service, not a backup product. Using a bot to park large
  amounts of encrypted data is not what it's designed for; Telegram may rate-limit, restrict, or delete the bot or the
  channel at any time and offers no durability guarantee. Treat this as a convenient *extra* copy, not your only
  backup, and keep volumes personal-scale. You are responsible for complying with Telegram's ToS.
- Bots can download at most 20 MB per file, so chunks are 19 MiB; bots should post ~20 messages/minute per channel, so
  KBOS waits 3 s between uploads (≈ 380 MiB/min at best) and retries with backoff on rate limits and errors.
- Telegram only lets bots delete messages for 48 hours, so dropping old snapshots (beyond 30) removes them from the
  index; older channel messages may stay in the channel (still encrypted).
