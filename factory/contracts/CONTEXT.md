# contracts/ — the shapes that cross boundaries

## Purpose
JSON Schemas for every object passed between stages, services, and the dashboard. Python validates stage outputs
against these (`runtime/schemas.py`); the dashboard's TypeScript types mirror them (`app/web/src/lib/types.ts`).

| Schema | Produced by | Consumed by |
|---|---|---|
| `spec.schema.json` | director (stage 01) | researchers, writer, verifier, human approval |
| `evidence.schema.json` | researcher (stage 02) | writer, verifier |
| `report.schema.json` | writer (stage 03) | verifier, dashboard, Docs export |
| `verification.schema.json` | verifier (stage 04): issues incl. `scope` and `missing_output`, optional honest `close` (M67) | scheduler (repair/blocked), dashboard |
| `memory-proposal.schema.json` | `memory.Decision` | chat `done` event, Memory screen |
| `event.schema.json` | `runtime/events.py` | SSE, Workers/Research screens, `kbos monitor` |
| `graph.schema.json` | `graphify/model.py` (`graph.json`) | `graphify/query.py`, `graph.html` viewer, MCP `graph_*`, anyone reading graph.json |
| `context-manifest.schema.json` | `context/compiler.py` | stored as an artifact per model call (debug, compare) |

## Rules
- Change a schema → update its producer, its consumers, and the TS type in the same change.
- Additive changes only for shipped schemas; breaking changes bump `workflow_version`.

## Three kinds of check (M67)
A stage result can be right in one way and wrong in another, so checks are recorded apart, as `check` events with a `tier`:
- **structure:** it parses and has the declared shape (`runtime/schemas.validate`, every task). A script decides.
- **relationship:** it was made from the current accepted inputs. Each artifact stores `inputs` (`[{id, content_hash}]`,
  migration 0042); if an input was replaced while the task worked, the result is kept but marked stale
  (`runtime/artifacts.relationship`). A newer result replaces an older one (a rerun of the task, or a rewrite naming it in
  `replaces`) and everything made from the old one gets `stale_reason` plus an `artifact_stale` event. Nothing is deleted
  or rerun on its own; `run_detail()["stale"]` lists them.
- **outcome:** it serves the brief. The verifier decides, then you. A parser can't certify that.
