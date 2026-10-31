# factory/config/ — settings, personas, policies (configure once, every run uses it)

## Purpose
Everything that shapes behavior without code: settings, agent personas, tool and retention policies.
**No secrets here** — settings name the env var (`api_key_env`), `.env` holds the value.

## File map
| Path | What | Who reads it |
|---|---|---|
| `settings.example.toml` | Template, tracked in git | `kbos install` copies it |
| `settings.toml` | **Your** settings (gitignored): mode, privacy, providers + model ids, budgets | `kbos.config.load_settings` (via `kbos.paths.settings_file`) |
| `agents/*.yaml` | Personas (director, researcher, coder, analyst, writer, verifier + custom) | `runtime/personas.py` |
| `specialists/*.md` | Expert lenses any worker can take on (more via `kbos agents import`, kept in `data/specialists/`) | `runtime/specialists.py` |
| `teams/*.yaml` | Team templates (saved swarms): seats with a role, specialist, model and the files they deliver (yours in `data/teams/`) | `runtime/teams.py` |
| `security/rules.yaml` | Static security rules `kbos secure audit` checks (M43) | `security/audit.py` |
| `council/seats/*.yaml` | Council seats: one business question each (plus the `--ship` review seats, M45) (private named lenses in `data/council/lenses/`) | `runtime/council.py` |
| `policies/permissions.yaml` | Which tools need approval / use the network | `tools/__init__.py` |
| `policies/model-routing.yaml`, `policies/model-licenses.csv` | Which kind of data may reach which model; each model's license (M54) | people; `cli/doctor.py` |
| `review/prompt.md` | The code reviewer's instructions (`kbos review`, the GitHub `ai-review` check) | `review/run.py`, `ops/scripts/ai_review.py` |
| `policies/retention.yaml` | How long events/conversations are kept | `runtime/maintenance.py` |
| `wiki/SCHEMA.md` | How the LLM wiki writes pages (sections, links, tone) | `wiki/` (`kbos wiki compile`) |
| `vocabulary/*.yaml` | Term types (ArchiMate + schema.org), named relations and the glossary shape (versioned) | `vocab/` (`kbos vocab`, import tagging, wiki) |

## Precedence
env var `KBOS_<SECTION>__<KEY>` > `factory/config/settings.toml` > `factory/config/settings.example.toml` > code defaults.

## Common edits
- Add API keys → `.env` (not here). Change a model id → `[providers.<name>] model`.
- Go fully private → `[privacy] level = "local"` and `[models] default = "ollama"`.
- New persona → copy `factory/templates/agent-persona.yaml` to `agents/<name>.yaml` (or use the Agents screen).
