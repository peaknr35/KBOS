# factory/config/specialists/ — expert lenses any worker can take on

One markdown file per specialist: frontmatter `name`, `description`, optional `emoji`, `division`, `role`
(researcher | coder | analyst | writer | verifier), then the instructions. Loaded by `app/src/kbos/runtime/specialists.py`.

| File | Lens |
|---|---|
| `code-reviewer.md` | correctness, security, data safety, tests; BLOCKER / SUGGESTION / NIT |
| `reality-checker.md` | gates "done" against what was asked; SHIP / SHIP WITH FIXES / NOT READY |
| `ux-researcher.md` | user patterns from evidence, severity, smallest test |
| `growth-marketer.md` | funnel, biggest leak, up to three experiments |
| `sales-closer.md` | offer, pitch, objections, follow-up; no invented proof |
| `finance-analyst.md` | inputs, arithmetic, three scenarios, the downside first |
| `security-auditor.md` | context first, scanner, proof per finding, every variant, boring fixes (M43) |
| `design-reviewer.md` | tokens, contrast, focus, touch targets, colour never alone, phone width, states (M44) |

More specialists: `kbos agents import <folder>` copies any folder of files in this shape into `data/specialists/`
(private, never committed). `kbos agents list|star|unstar|set <slug> --role`. Crew lines name one with
`label [role @slug]: brief`; `kbos dispatch --specialist <slug>` gives a whole run that lens. KBOS's own rules always
come after the lens and win.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../agents/`, `../council/`, `../policies/`, `../review/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
