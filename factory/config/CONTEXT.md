# factory/config/ — settings, personas, policies (configure once, every run uses it)

## Purpose
Everything that shapes behavior without code: settings, agent personas, tool and retention policies.
**No secrets here** — settings name the env var (`api_key_env`), `.env` holds the value.

## File map
| Path | What | Who reads it |
|---|---|---|
| `settings.example.toml` | Template, tracked in git | `kbos install` copies it |
| `settings.toml` | **Your** settings (gitignored): mode, privacy, providers + model ids, budgets | `kbos.config.load_settings` (via `kbos.paths.settings_file`) |
| `agents/*.yaml` | Personas (director, researcher, writer, verifier + custom) | `runtime/personas.py` |
| `policies/permissions.yaml` | Which tools need approval / use the network | `tools/__init__.py` |
| `policies/retention.yaml` | How long events/conversations are kept | `runtime/maintenance.py` |
| `wiki/SCHEMA.md` | How the LLM wiki writes pages (sections, links, tone) | `wiki/` (`kbos wiki compile`) |

## Precedence
env var `KBOS_<SECTION>__<KEY>` > `factory/config/settings.toml` > `factory/config/settings.example.toml` > code defaults.

## Common edits
- Add API keys → `.env` (not here). Change a model id → `[providers.<name>] model`.
- Go fully private → `[privacy] level = "local"` and `[models] default = "ollama"`.
- New persona → copy `factory/templates/agent-persona.yaml` to `agents/<name>.yaml` (or use the Agents screen).
