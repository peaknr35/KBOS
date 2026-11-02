# Access that ends (M65)

An agent that "goes rogue" usually didn't: someone gave it the keys, a vague goal and no end, and it chased the
goal as far as that access let it. KBOS follows three rules before an agent touches your computer, your money or
your business:

1. **One specific, written job.** "List the files in Downloads older than 90 days", not "clean up my computer".
2. **It proposes, you approve, it acts.** Anything off the safe allow-list asks you first, whatever access it has.
3. **Access ends.** At the time limit, when the run it was given for finishes, or when you end it.

## How
Keep standing computer access at **read** (`kbos computer access read`). When a job needs more:
```bash
kbos grant computer commands --job "list the files in Downloads older than 90 days" --for 2h
kbos grant computer commands --job "…" --run <run id>      # only that run, ending when it finishes
kbos grant list
kbos grant end <grant id>
```
Or use Connections → This computer → **Access that ends**, which shows each open grant, its job, the time left and
**End now**. `kbos doctor` warns when standing access is above read.

## Money and anything you'd regret
Mark a connector `needs_grant = true` in settings.toml (`[[connectors]]`) for banking, payments or anything else that
moves money. It stays hidden from agents until you grant it for one job:
`kbos grant connector:<name> --job "find the subscriptions I haven't used in 90 days and show me the list" --for 30m`.

## Who can grant
Only you, from the CLI or the dashboard. AI tools can see grants over MCP (`grants`, read-only) and must ask you for
one, naming the job.
