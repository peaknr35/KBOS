# factory/config/council/seats/ — one council seat per file

Each `<key>.yaml` owns one business question (fields and the seat table: `../CONTEXT.md`). Add a role seat by copying
one of these; add a seat modelled on a public figure's published work with `kbos council lens add` (it stays private,
in `data/council/lenses/`).

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** everything outside this folder; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
