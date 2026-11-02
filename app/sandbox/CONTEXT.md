# sandbox/ — where KBOS runs code

## Purpose
A separate container that executes Python snippets for the `run_code` tool. It is the only place
model-written code ever runs.

## File map
| File | Owns |
|---|---|
| `server.py` | Stdlib HTTP server: `GET /healthz`, `POST /run {code, timeout}` → `{exit_code, stdout, stderr, timed_out}` |
| `Dockerfile` | Non-root image, nothing installed beyond Python |

## Invariants (enforced by compose.yaml + server.py, not by trust)
- On the `sandboxnet` network marked `internal: true` → no internet. Only `api`/`worker` can reach it.
- Read-only root filesystem; `/work` and `/tmp` are small tmpfs mounts.
- No secrets in its environment, no host volume, no Docker socket.
- `mem_limit`, `cpus`, `pids_limit`, `cap_drop: ALL`, `no-new-privileges`; per-run rlimits + timeout ≤ 30s; each run is its own process group, killed whole on timeout and when it ends.

## Verify
`docker compose up sandbox` then from the api container:
`python -c "import httpx;print(httpx.post('http://sandbox:8790/run',json={'code':'print(1+1)'}).json())"`.
Tool-side tests: `pytest quality/tests/unit/test_tools.py -k sandbox`.
