# ops/ — running, shipping, and checking KBOS

| Folder | Holds |
|---|---|
| `deploy/` | `Dockerfile` (used by the root `compose.yaml`), Cloud Run guide, SearXNG settings for web search |
| `benchmarks/` | the trust benchmark on other memory systems (Mem0, Letta), in their own venv (M61) |
| `scripts/` | maintenance scripts: smoke test, ICM structure check, public-copy publisher |

Everyday running doesn't need this folder: `START.bat` / `start.sh` / `kbos up` at the root.

Verify: `docker compose up --build` (needs Docker) · `.venv/Scripts/python ops/scripts/check_icm.py`

## Work here (the contract)
- **Load:** this file, then the one script or config the task names. If the task is in a subfolder (`benchmarks/`, `deploy/`, `scripts/`), read that folder's guide next and stop reading here.
- **Skip:** `../KB OS/`, `../_archive/`, `../app/`, `../changelog/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Scripts are read-only checks or builds unless this guide says otherwise; say what a script writes.
    2. Never push, publish or deploy from a script without the owner asking.
    3. Run the script once on this repo and read its output.
- **Outputs:** one script or config, and its row in this guide.
- **Human check:** The owner runs the command in this guide and reads what it reports.
