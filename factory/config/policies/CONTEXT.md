# config/policies/ — enforced rules (read by code, not by models)

| File | Read by | Controls |
|---|---|---|
| `permissions.yaml` | `app/src/kbos/tools/__init__.py`, `app/src/kbos/computer/actions.py` | which tools need your approval, which use the network; `computer:` commands that run on their own and the deny-list |
| `retention.yaml` | `app/src/kbos/runtime/maintenance.py` (`kbos maintenance`) | how long events, conversations, forgotten memories are kept |

Memory admission rules are code (`app/src/kbos/memory/metamemory/admission.py`) + `[memory]` in settings — see `docs/concepts/memory.md`.
