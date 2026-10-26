# ops/ — running, shipping, and checking KBOS

| Folder | Holds |
|---|---|
| `deploy/` | `Dockerfile` (used by the root `compose.yaml`), Cloud Run guide, SearXNG settings for web search |
| `scripts/` | maintenance scripts: smoke test, ICM structure check, public-copy publisher |

Everyday running doesn't need this folder: `START.bat` / `start.sh` / `kbos up` at the root.

Verify: `docker compose up --build` (needs Docker) · `.venv/Scripts/python ops/scripts/check_icm.py`
