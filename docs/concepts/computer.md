# KBOS and your computer

KBOS can learn the machine it runs on and, if you let it, act on it. You choose how far it goes, and every step past
reading waits for your OK.

## What it learns (always read-only)
`kbos computer scan` (and every `kbos sync`) saves a **Computer profile** to your knowledge, plus one fact memory:
- OS, CPU, RAM, and drives with free space;
- your user folders and the folders KBOS syncs;
- your projects and git repositories;
- installed apps;
- developer tools and their versions.

Agents, card context and `kbos ask` can then answer "where is that project?", "do I have docker?", "which drive has
room?".

It never reads browser profiles or history, credentials, keys, `.env` files, or anything in `sync_exclude`.

`kbos computer suggest` lists folders worth syncing that aren't synced yet. You add the ones you want; KBOS never
adds them itself.

## What it may do: three levels
`kbos computer access read|commands|full`, or the Connections screen. `kbos doctor` shows the current level.

| Level | KBOS can |
|---|---|
| **read** (default) | read the profile and the files inside your synced folders |
| **commands** | also run commands. Read-only ones (`git status`, `dir`, `--version`, `Get-Process`…) run on their own; anything else waits for your approval with the exact command shown. Writing a file or opening something on screen always asks. |
| **full** | also use desktop-control connectors (mouse, keyboard, apps: an MCP server added with `--desktop`), and every action asks |

Approvals arrive where you already look: the run waits for you, a board card goes to Waiting, and the dashboard,
`kbos answer` or WhatsApp take your yes or no.

## Hard limits (whatever the level)
- Commands run as you, never elevated (no `runas`/`sudo`), and only inside your synced folders, with a timeout.
- A deny-list is refused **even if approved**: formatting a drive, `rm -rf /`, `reg delete`, shutdown, turning off
  security, credential dumping, deleting shadow copies.
- A command only runs on its own when it has no chaining (`;` `&&` `|`), no redirection, no absolute path or `..`
  that could leave the folder, and nothing that looks private.
- The rules are yours to edit: `factory/config/policies/permissions.yaml` → `computer:`.

Code: `app/src/kbos/computer/`.
