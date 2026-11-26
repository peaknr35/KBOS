# factory/config/ — settings, personas, policies (configure once, every run uses it)

## Purpose
Everything that shapes behavior without code: settings, agent personas, tool and retention policies.
**No secrets here** — settings name the env var (`api_key_env`), `.env` holds the value.

## File map
| Path | What | Who reads it |
|---|---|---|
| `settings.example.toml` | Template, tracked in git | `kbos install` copies it |
| `client-profile.toml` | Locked-down Regulated SMB appliance preset (`privacy = "local"`, `local_allow = []`, `trust_level = "review"`, `qwen2.5:14b`, all outbound channels off) | Copy to `settings.toml` for CPA/Tax & AEC client pilots |
| `settings.toml` | **Your** settings (gitignored): mode, privacy, providers + model ids, budgets | `kbos.config.load_settings` (via `kbos.paths.settings_file`) |
| `agents/*.yaml` | Personas (director, researcher, coder, analyst, writer, verifier + custom) | `runtime/personas.py` |
| `specialists/*.md` | Expert lenses any worker can take on (more via `kbos agents import`, kept in `data/specialists/`) | `runtime/specialists.py` |
| `teams/*.yaml` | Team templates (saved swarms): seats with a role, specialist, model and the files they deliver (yours in `data/teams/`) | `runtime/teams.py` |
| `security/launch-checklist.yaml` | What to have in place before launching something you build (M65) | `security/launch.py` |
| `security/rules.yaml` | Static security rules `kbos secure audit` checks (M43) | `security/audit.py` |
| `council/seats/*.yaml` | Council seats: one business question each (plus the `--ship` review seats, M45) (private named lenses in `data/council/lenses/`) | `runtime/council.py` |
| `policies/permissions.yaml` | Which tools need approval / use the network | `tools/__init__.py` |
| `policies/model-routing.yaml`, `policies/model-licenses.csv` | Which kind of data may reach which model; each model's license (M54) | people; `cli/doctor.py` |
| `review/prompt.md` | The code reviewer's instructions (`kbos review`, the GitHub `ai-review` check); M67 added the `scope` (changes nobody asked for, judged against the commit messages) and `unverified` categories | `review/run.py`, `ops/scripts/ai_review.py` |
| `policies/retention.yaml` | How long events/conversations are kept | `runtime/maintenance.py` |
| `wiki/SCHEMA.md` | How the LLM wiki writes pages (sections, links, tone) | `wiki/` (`kbos wiki compile`) |
| `vocabulary/*.yaml` | Term types (ArchiMate + schema.org), named relations and the glossary shape (versioned) | `vocab/` (`kbos vocab`, import tagging, wiki) |

M67 settings: `[models] context_windows` (context packs, `context/pack.py`), `[routes]` (a task shape → "provider/model";
seat model → route → `[roles.<role>]` → run → persona → default), `[observer]` (the session observer, log-only first).
No new audit gate came with routing: the verifier and the pre-push `kbos review` are the fresh-context check.

## Precedence
env var `KBOS_<SECTION>__<KEY>` > `factory/config/settings.toml` > `factory/config/settings.example.toml` > code defaults.

## Common edits
- Add API keys → `.env` (not here). Change a model id → `[providers.<name>] model`.
- Go fully private → `[privacy] level = "local"` and `[models] default = "ollama"`.
- New persona → copy `factory/templates/agent-persona.yaml` to `agents/<name>.yaml` (or use the Agents screen).

## Work here (the contract)
- **Load:** this file, then the one file you change (`settings.toml`, a persona, a policy).
- **Skip:** every other config file; code.
- **Process:**
    1. Edit `settings.toml` (yours, gitignored) or the example for everyone.
    2. No secrets here: name the env var; the value goes in `.env`.
    3. Run `kbos doctor` and read the rows for what you changed.
- **Outputs:** one config file.
- **Human check:** The owner reads the doctor row for the change (for example "memory trust level: review") and confirms it says what they meant.
- **System role:** The parameters (leverage point #12). Many behaviour-shaping numbers are still hardcoded in code (trust-ladder steps, judge bands), not here.
