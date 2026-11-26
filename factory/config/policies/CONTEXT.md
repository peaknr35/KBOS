# config/policies/ — enforced rules (read by code, not by models)

| File | Read by | Controls |
|---|---|---|
| `permissions.yaml` | `app/src/kbos/tools/__init__.py`, `app/src/kbos/computer/actions.py` | which tools need your approval, which use the network; `computer:` commands that run on their own and the deny-list |
| `model-routing.yaml` | people (documents what code enforces: `config.provider_allowed`, `privacy.data_class`) | which kind of data may reach which model: client and restricted data stay local (M54) |
| `model-licenses.csv` | `cli/doctor.py` (licenses line) | the license of each model you run: fill from the real license, every field starts as VERIFY |
| `retention.yaml` | `app/src/kbos/runtime/maintenance.py` (`kbos maintenance`) | how long events, conversations, forgotten memories are kept |

Memory admission rules are code (`app/src/kbos/memory/metamemory/admission.py`) + `[memory]` in settings — see `docs/concepts/memory.md`.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../agents/`, `../council/`, `../review/`, `../security/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
