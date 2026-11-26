# Playbook: support triage (the five tickets every install gets)

Start with `kbos doctor`: most tickets are one of its rows. Then find the symptom below. Propose before you move:
never delete `data/`, never print `.env`, never paste a token into a chat, ticket or URL.

| Symptom | Check | Fix |
|---|---|---|
| **Login / token**: dashboard asks for a token, 401 everywhere | doctor rows `exposure`, `server`; is `KBOS_API_TOKEN` set in `.env`? | paste the token from `.env` into Settings (the browser keeps it, the server never sends it). Lost it: set a new one in `.env`, `kbos up --restart`, paste the new one. On the phone door it's your Tailscale login, not the token |
| **Won't start**: "bound to … without KBOS_API_TOKEN" | `[server] host`, `kbos serve --host`, `[server] allowed_hosts` | that refusal is the safety net: set `KBOS_API_TOKEN`, or bind to 127.0.0.1 again. Never remove the check |
| **Run stuck or failed** | `kbos monitor <run-id>` | [recover-run.md](recover-run.md) |
| **Import failed** | doctor `imports set aside`; `kbos sync --plan`; the Jobs screen | a file that hung or crashed the reader is set aside, not retried forever: fix or remove the file, then `kbos sync`. A wrong folder: fix `[[knowledge.sync]]`. A paused import: the daily budget (doctor `daily budget`) |
| **Database locked / "database is locked"** | doctor `database`, `server`; is a second KBOS (old window, `kbos serve` + `kbos up`) running? | close the extra process, `kbos up --restart`. WAL + a 30 s busy timeout make this rare; it repeating means two writers or a stalled disk (doctor `disk`). Never delete `kbos.sqlite-wal` while KBOS runs: it holds your latest writes |
| **Data looks wrong or gone** | `kbos backup restore-test` (is there a whole copy?), the Telegram snapshot list | restore runbook: [docs/operations/backups.md](../../docs/operations/backups.md#restore-runbook). Stop KBOS before putting any copy back |
| **Spend surprise** | doctor `daily budget`, `security: hard spend cap`; `/api/spend` | `[budget] daily_usd` pauses background work; `hard_daily_usd` stops every paid call. Local models keep working |

When it's a bug: write a test that reproduces it before fixing (see [implement-feature.md](implement-feature.md)).
