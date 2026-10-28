# Connect KBOS to everything (connectors)

The other pages here plug AI tools *into* KBOS. This one goes the other way: KBOS plugs into your services, the way
Claude takes connectors. Then you only talk to KBOS. Each connector teaches it more and gives its agents more to work
with.

A connector is any **MCP server**: a local command (`npx …`, `uvx …`, a script) or an HTTP URL. KBOS gets:
- **its tools** as `<connector>_<tool>`, for research, the board and dispatched runs;
- **its data**, when you pick resources or read-only tools to sync: it lands in your knowledge, so search, the wiki,
  card context and sleep all see your CRM, docs, tickets or accounts.

## Three ways to add one
1. **Import what Claude already has.** Run `kbos connect import` to preview (nothing is saved), then
   `kbos connect import --yes`. On the Connections screen, click *Import from Claude*. KBOS reads `~/.claude.json`
   (Claude Code) and `claude_desktop_config.json` (Claude Desktop) and handles each server like this:
   - local commands come over as they are;
   - a token written inside Claude's file becomes a variable name. Add `--move-secrets` to copy the value into KBOS's
     `.env`; it's never shown and never stored anywhere else;
   - a server that signs in with OAuth in Claude needs an API token in `.env`. If `.env` already has
     `<NAME>_API_KEY` or `<NAME>_TOKEN`, KBOS uses it;
   - KBOS itself is skipped (it never connects to itself).
2. **From the terminal.**
   ```
   kbos connect add crm --url https://mcp.example.com/mcp --header "Authorization=Bearer ${CRM_TOKEN}"
   kbos connect add files --command npx --arg -y --arg @modelcontextprotocol/server-filesystem --arg E:/Projects --sync-resources
   ```
3. **On the Connections screen**, click **+ Connector**.

Then `kbos connect test <name>` lists its tools and `kbos connect tools <name>` shows which run on their own.

## Safety
| What | How |
|---|---|
| Tools that only read | run on their own (the server marks them read-only) |
| Tools that change something | wait for your OK (the run waits; a board card goes to Waiting) |
| `--ask-always` (`approval = "all"`) | every call waits for your OK |
| Desktop control (`--desktop`) | only with `kbos computer access full`, and every call waits for your OK |
| Privacy level `local` | network connectors are off; local ones still work |
| Secrets | only in `.env`; connectors name them (`${CRM_TOKEN}`), never hold them |

## Syncing connected data into your brain
For each connector, choose what to keep:
- `sync_resources = ["*"]` (or URI prefixes) reads its resources;
- `sync_tools = [{ tool = "open_deals", title = "Open deals" }]` saves a read-only tool's output, for example "this
  month's invoices".

`kbos connect sync <name>` runs one connector now, and `kbos sync` (the nightly task) runs them all. Unchanged
content is skipped. Documents are labelled `connector:<name>` under project `<name>`.

## Check it
`kbos connect list` · `kbos doctor` (connectors line) · Connections screen.
Code: `app/src/kbos/connectors/`.
