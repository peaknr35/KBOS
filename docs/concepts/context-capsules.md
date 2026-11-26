# Context capsules: take your project to any AI with one ID

You work something out with Claude, then want ChatGPT, Gemini or a local model to carry on. Usually you copy and paste,
and the important part (the budget, "it must run offline", what you already decided) gets lost in a short summary.

KBOS lets you keep that context as a **capsule** with an ID, like `ctx_7F9K2Q`, and hand it to another AI instead.

## Receipts and capsules

- **A receipt** is the ID every Claude Code answer gets (`rcpt_…`), like the number on a grocery receipt. It is only a
  pointer: no answer text is stored, and it never becomes memory. Receipts are kept 30 days.
- **A capsule** exists only when you, or the AI, say "save this context". It keeps:
  - what **you said**, apart from what the **AI suggested**;
  - **decisions**, **constraints** and **open questions**;
  - the **model** that answered, and when;
  - the **snapshot it continues**, so the chain shows who said what;
  - **files** you chose, by reference;
  - who may read it: a share link that ends on its own, or when you revoke the capsule.

Nothing saves itself. A wrong AI answer can't quietly become "truth" for every other tool. Even inside a capsule, an
AI's answer is always shown as an *unverified suggestion*, and capsules never feed recall, claims or sleep. To make
one item a real memory, you promote it, and AI suggestions wait for your review.

## Using it

| Where | Save | Load |
|---|---|---|
| Dashboard (Ask) | **Save snapshot** under an answer | **Continue with another model**: a new chat that carries it, with any model you pick |
| Claude Code | say "save this context", or `kbos capsule save --from rcpt_…` (`kbos receipts` lists them) | MCP `load_context("ctx_…")` |
| Any MCP tool (ChatGPT connector, Cursor…) | MCP `save_context` | MCP `load_context` / `list_contexts` |
| An app that can't connect (Gemini web, a phone chat app) | — | `kbos capsule show ctx_… --paste` (Markdown) or `--ctp` (Context Transfer Protocol 0.1 JSON) |

Other commands:
- `kbos capsule history ctx_…`
- `kbos capsule share ctx_… --days 2`: a read-only link, which is an M65 grant you can end early;
- `kbos capsule revoke ctx_… [--purge]`;
- `kbos capsule promote ctx_… 0`.

## What it is not

- **Not magic.** A bare ID pasted into an app that can't reach KBOS does nothing. That app needs the paste or CTP text.
- **Not fewer tokens by itself.** The next model still reads the context. The test below measures how much.
- **Not new.** CTP (a JSON "context capsule"), PromptQL and Mnemoverse all move context between AIs. KBOS adds the
  parts a handoff needs to be trusted: labels for who said what, a version chain, revocable access, and keeping
  capsules out of memory.

## Does it beat copy-paste?

`ops/benchmarks/run_portability.py` hands 6 made-up projects (20 hard constraints) to the next model three ways:
- a pasted summary of at most 80 words;
- a capsule;
- the whole conversation.

It counts the constraints that survive and the tokens it costs. The pass rule was fixed before the first run: at least
20 points more kept than the paste, at no more than 3× its tokens.

**First run (local qwen2.5:7b-instruct): it did not pass.**

| | Constraints kept | Tokens |
|---|---|---|
| Pasted summary | 18 of 20 | 320 |
| Capsule | 18 of 20 | 875 |
| Whole conversation | 20 of 20 | 1,573 |

No arm led the next model to break a constraint. So today a capsule's case is less typing (one ID instead of a
200-word paste) and a handoff you can check: labels, history, revoking. It is not "remembers more than a summary".
Details: `history/milestones/M68-context-capsules/spec.md`.
