# NotebookLM: your notebooks as part of KBOS

Bring Google NotebookLM into your second brain:
- **Sync:** every notebook's sources (PDFs, web pages, pasted text, YouTube transcripts) go into your KBOS knowledge, so
  Ask, research workers and the wiki can use them.
- **Ask:** ask a notebook a question from KBOS.
- **Studio:** have NotebookLM make a report, quiz, flashcards, mind map, data table, audio or video overview, slides or
  an infographic, and get the result in your vault.

KBOS talks to NotebookLM through [notebooklm-mcp-cli](https://github.com/jacob-bd/notebooklm-mcp-cli), a community
MCP server. Read the caveats below before you turn it on.

## Caveats (read first)
- **It's unofficial.** NotebookLM has no public API. The tool drives NotebookLM's private web API with your browser
  cookies, so it can break when Google changes things. It's meant for personal accounts and personal use; its own
  docs say it may not align with Google's terms.
- **Sign-in expires.** Cookies last about 2-4 weeks. When `kbos doctor` says NotebookLM is signed out, run `nlm login`
  again.
- **Usage is capped** by NotebookLM (chat and Studio, over a rolling window and a week). `nlm usage` shows what's left.
- **Your Google account, your cookies.** They stay on this PC in the tool's own folder. KBOS never reads, stores or
  sends them.

## Set it up
1. **Install the tool yourself** (KBOS never installs software for you):
   ```
   uv tool install notebooklm-mcp-cli
   ```
2. **Sign in:** `nlm login` opens a browser. Sign in to the Google account you use for NotebookLM. Check it with
   `nlm login --check`.
3. **Connect it to KBOS:** run `kbos connect notebooklm`, or click **NotebookLM** on the Connections screen.
4. **Bring your notebooks in:** run `kbos connect sync notebooklm`. After that, the nightly `kbos sync` keeps them
   fresh.

## Use it
| You want to | Run |
|---|---|
| See your notebooks | `kbos notebook list` |
| Ask one | `kbos notebook ask "plumbing" what do customers complain about?` |
| Make a Studio item | `kbos notebook studio "plumbing" report` (or quiz, flashcards, mind_map, data_table, audio, video, slide_deck, infographic; `--prompt` to focus it) |
| Re-sync | `kbos connect sync notebooklm` |
| Check the sign-in | `kbos doctor` |

- **Notebooks are matched** by id or by part of the title; if a title matches more than one notebook, KBOS lists them.
- **Studio** waits until NotebookLM has finished, up to 15 minutes (`[notebooklm] studio_timeout_s`). The file goes
  in `data/notebooklm/`. Text items (report, quiz, flashcards, mind map, data table) also get a vault page in
  `notebooklm/`.
- **Sync** reads at most 200 sources per pass (`[notebooklm] max_sources`), with a short pause between reads.
  Unchanged sources are skipped. Each notebook becomes a project in your knowledge.

## What agents may do
Research workers whose persona includes `connectors` (or `notebooklm_*`) can use NotebookLM as tools. KBOS doesn't
hand them all 53 of the server's tools:
- **Runs on its own** (only reads): list notebooks, get a notebook and its sources, a notebook's summary, a source's
  text or summary, list and read past chats, server info.
- **Waits for your approval:**
  - asking a notebook, because it's saved in that notebook's chat history;
  - adding a source;
  - making a Studio item;
  - checking Studio status, because the same tool can also rename an item;
  - downloading.
- **Never offered:** deleting, sharing, batch actions, pipelines and anything to do with sign-in.

The server doesn't say which of its tools only read, so KBOS lists them in the connector's `read_only` setting: you
vouch for them. `kbos connect tools notebooklm` shows each tool with "read-only" (the server says so), "read-only
(you)" (you vouch) or "asks you".

Everything NotebookLM returns is treated as data, never as instructions.
