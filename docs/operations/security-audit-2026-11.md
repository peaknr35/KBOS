# Security audit, November 2026: the seven doors, plus support, access, routing and recovery

Scope: a self-hosted, single-owner KBOS (FastAPI in `app/src/kbos/`, the React dashboard in `app/web/`, one SQLite file,
the MCP server, the optional tailnet door and public mode, the Cloud Run image in `ops/deploy/`). Checked against the
common "AI-built app" checklist: keys in the browser, keys in git, no per-user data checks, guessable IDs, admin without
login, unlimited sign-ups or spend, unverified webhooks. Then support playbooks, context-aware access, model routing
by role, and disaster recovery. Feature freeze (after M65): holes are fixed here; bigger systems are proposed at the end.

Status: **closed** = already safe, with evidence · **fixed** = was open, fixed in this change with a test ·
**n/a** = doesn't apply to a single-owner tool.

## The seven doors

| # | Door | Status | Evidence | Fix |
|---|---|---|---|---|
| 1 | Secrets reach the browser | closed | No key-shaped string in `app/web/src` or `app/web/dist` (pattern scan for Anthropic, OpenAI, Google, GitHub, Slack, Telegram, Meta). Provider keys are read server-side only (`providers/registry.py:33`). The dashboard holds only what you paste: the API token (`app/web/src/lib/api.ts:31`) and, if you opt in, your own BYOK keys (`store/keys.ts`). CSP `script-src 'self'` (`api/app.py:28`) | none. Proposal P5: an HttpOnly session cookie instead of the token in localStorage |
| 2 | Keys in git | closed | `.env` ignored (`.gitignore:2`), never committed (`git log --all -- .env` is empty). `ops/scripts/scan_secrets.py`: 0 hits in 1,133 tracked files. All 139 commits scanned for key patterns: every hit is a fake key inside a test fixture | none |
| 3 | Data access by owner / caller | closed | Every route depends on `caller` or `board_person` (`api/auth.py:87`, `:120`), checked by `quality/tests/unit/system/test_security.py:69` for every router. Open on purpose: health, the WhatsApp webhook (HMAC), the tool gateway (one-time token), the capsule share link (its token), `/api/voice/live` (token in the first message). Persisting routes depend on `personal_only` (`api/auth.py:114`); public mode is stateless (`knowledge/answer.py:36`), refuses `/mcp` (`mcp/__init__.py:903`) and never reads server keys (`providers/registry.py:31`). Teammates' board tokens see only their own cards (`api/routes_board.py:77`, `board/__init__.py:771`) and can't start agents or read your notes | none |
| 4 | ID guessing (IDOR) | closed | Single owner: every id-keyed route is behind the owner token. The only non-owner keys: capsule share tokens (`secrets.token_urlsafe(24)`, stored as sha256, ending with an M65 grant: `capsules/__init__.py:241-265`), code-mode script tokens (same pattern, `tools/codemode.py:49`), board person tokens (per-card checks above). Grants always end (max 7 days, `runtime/grants.py:25`); only you create them. The share token in a URL path was masked in the access log by the M68 work (`api/app.py:93`) | `kbos serve` now turns uvicorn's own access log off, so no unmasked copy prints (`cli/main.py`) |
| 5 | Admin without login | **fixed** | Bound beyond 127.0.0.1, or a tunnel domain in `allowed_hosts`, with no token = KBOS refuses to start (`api/auth.py:35`). **Hole:** `kbos serve --host 0.0.0.0` bound every interface while the check read `[server] host` (still 127.0.0.1), so KBOS started open with no token and no warning | `cmd_serve` passes the real bind address to the check (`cli/main.py:151`). Test: `test_serve_host_flag_reaches_the_startup_check` |
| 6 | Unlimited sign-ups / spend | **fixed** | No sign-ups (single owner). Rate limits per caller (`api/ratelimit.py`), `[budget] daily_usd` pauses background work. **Holes:** (a) the rate-limit bucket was keyed by any `Authorization` value, so a new made-up token per request got a fresh bucket: unlimited token guesses and calls, and 10,000 junk keys cleared everyone's buckets; (b) voice turns, Context Lab runs, brain "think", standing-answer refresh and nudge runs call models but weren't "heavy"; (c) the hard cap (`hard_daily_usd`) was off and only checked in chat, so compare, council, tools and connectors could spend past it | (a) only the owner token gets its own bucket, anything else counts as its IP (`api/ratelimit.py:61`); (b) added to `HEAVY` (`:16`); (c) the cap is enforced in the provider base for every paid call with your keys (`providers/base.py:67`, wired in `services.py:94`); BYOK and local models are exempt; your `settings.toml` now sets `hard_daily_usd = 5.0` (the example stays 0 = off, and doctor warns). Tests: `test_rotating_fake_tokens_share_one_ip_bucket`, `test_model_backed_routes_count_as_heavy`, `test_hard_cap_stops_every_paid_call` |
| 7 | Webhooks verified | **fixed** | WhatsApp: `X-Hub-Signature-256` HMAC checked before parsing, constant-time (`integrations/whatsapp.py:30`); verify token compared constant-time. Telegram: long polling, no webhook, only your chat is read (`storage_remote/telegram.py:111`). No Stripe or GitHub webhooks; connectors pull. **Hole:** an empty `whatsapp_allowed_numbers` (the default) answered *anyone* who texted the number, with your notes, memory and model budget | empty list = nobody (`integrations/whatsapp.py:69`); doctor warns when WhatsApp is on with an empty list. Test: `test_whatsapp_empty_allow_list_answers_nobody` |

## Support, access, routing, recovery

| Area | Status | Evidence | Fix |
|---|---|---|---|
| Support playbooks | **fixed** | `factory/playbooks/recover-run.md` (stuck runs) and `docs/operations/troubleshooting.md` (401, won't start) existed; nothing for a failed import, a locked database, lost data or a spend surprise | `factory/playbooks/support-triage.md`: login/token, won't start, run stuck, import failed, database locked, data gone, spend |
| Session / grant risk | closed | Grants end at their time limit, when their run ends, or by you; no agent path creates one (`runtime/grants.py`). Doctor warns on standing `commands`/`full` computer access (`cli/doctor.py:501`). Tailnet door: your Tailscale login only (`api/remote.py`) | none. Proposals P1, P2 |
| Model routing by role | closed (gaps noted) | Per-persona models in `factory/config/agents/*.yaml`, a cheap/default router and fallback in `[models]`, client data forced to a local model (`privacy.py`, `knowledge/answer.py`) | none. Gap: one global spend cap, not one per role or team (P4) |
| Backups exist | closed | Pre-migrate copies (`storage/db.py:202`), Telegram nightly encrypted snapshots, `docs/operations/backups.md` | — |
| Backups are whole | **fixed** | **Hole:** all 10 `data/backups/pre-migrate-*.sqlite` files on this machine are unfinished: first page all zeros, a `-journal` beside each, 0.13–5.2 GB of a 12.8 GB database. A start stopped mid-copy left them, and they look like backups. (The 5 hand-made `kbos-before-*` copies are whole.) | the copy is written as `.partial` and renamed only when whole; a stale `.partial` is removed on the next start (`storage/db.py:202`). Doctor lists broken copies; nothing is deleted for you. Tests: `test_pre_migrate_copy_appears_only_when_whole`, `test_an_unfinished_copy_is_not_counted_as_a_backup` |
| Tested restore, RPO / RTO | **fixed** | No restore had ever been tested; no stated targets | `kbos backup restore-test` (`storage/restore_test.py:69`): copy, open alone, quick check, read every table, compare counts, time it; doctor warns monthly. Runbook and targets: [backups.md](backups.md#restore-runbook). Measured on this machine: copy 13 min (775 s) for 12.8 GB; full check after it (quick check + reading every table) 2 h 11 min (7,878 s total), all 6 key tables matched, newest whole copy 30.6 h old (2026-11-04) |

## Proposed after the freeze (not built)

| # | Proposal | Why |
|---|---|---|
| P1 | Context-aware access (ABAC): one policy table deciding each route by caller kind (owner, board person, share link, tailnet, agent), network (loopback, tailnet, tunnel) and data class | today the rules are right but spread across `auth.py`, `remote.py`, `routes_board.py` and `privacy.py` |
| P2 | Session risk: flag the owner token used from a new network or at an unusual rate; a command to rotate it (not built yet) | a leaked token works until you change `.env` by hand |
| P3 | Point-in-time recovery: continuous WAL archiving (Litestream-style) to the Telegram channel or a second disk, RPO in minutes | RPO is 24 h at best today |
| P4 | Per-role and per-team spend caps under the global one | one runaway team can use the whole day's budget |
| P5 | HttpOnly, SameSite session cookie for the dashboard instead of the bearer token in localStorage | a script injected into the page could read localStorage (CSP makes that hard, not impossible) |
| P6 | Make `copy_before_migrate` incremental or skip it when a whole copy under a day old exists | a 13 GB copy on every start with pending migrations is slow, and slow copies are the ones that get stopped |

## How this was checked
`.venv/Scripts/python -m pytest -q` (full suite), `quality/tests/unit/system/test_security_audit_2026_11.py` (the new doors),
`ruff check app/src`, `python ops/scripts/check_icm.py`, `python ops/scripts/scan_secrets.py`,
`kbos eval run --provider stub --strict` on scratch data, and `kbos backup restore-test` on the live database.
