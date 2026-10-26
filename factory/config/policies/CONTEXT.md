# config/policies/ — enforced rules (read by code, not by models)

| File | Read by | Controls |
|---|---|---|
| `permissions.yaml` | `app/src/kbos/tools/__init__.py` | which tools need your approval, which use the network |
| `retention.yaml` | `app/src/kbos/runtime/maintenance.py` (`kbos maintenance`) | how long events, conversations, forgotten memories are kept |

Memory admission rules are code (`app/src/kbos/memory/policy.py`) + `[memory]` in settings — see `docs/concepts/memory.md`.
