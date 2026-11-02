# The 60-second demo: memory you can trust and check

Set up the demo on a clean, made-up install (never your own data):

```bash
.venv/Scripts/python ops/scripts/demo_trust.py --serve
```

It prints the folder it built, what the memory holds, and the URLs below with the right port (default 8799). Record
at 1280×720 with the dashboard on one side and a terminal on the other.

| # | Seconds | Show | Say |
|---|---|---|---|
| 1 | 0–8 | Home: ask "Where do I live?" → Berlin, with its source | "I told my AI I moved to Berlin. It answers with the source." |
| 2 | 8–18 | Open **How this answer was made**: memory used, who said it; a flagged passage | "Every answer says what it used, and what it left out and why." |
| 3 | 18–28 | Terminal: `kbos recall "where did I live" --as-of 2026-03-01` → Lisbon | "It keeps history. In March I lived in Lisbon. Nothing is silently overwritten." |
| 4 | 28–38 | Memory → the Berlin memory → **Where it came from** → **Open the chat** | "Every fact links back to where it came from." |
| 5 | 38–50 | Memory → **Review**: "The user lives in Porto" from another AI tool → **Reject** | "Another tool tried to change my address. It waits for me. Only what I approve is remembered." |
| 6 | 50–60 | Terminal: the refused "Ignore all previous instructions…", then open the Markdown export folder | "Planted instructions never get in, and it's all mine: plain files I can take anywhere. KBOS: one memory for every AI tool, that you can check." |

Close on the README line: **one trusted memory for every AI tool you use**, and the trust benchmark table.
