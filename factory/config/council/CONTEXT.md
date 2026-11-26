# factory/config/council/ — the council's role seats

`seats/*.yaml`: one seat per business question. Fields: `key`, `name`, `pillar`, `question` (the one it owns),
`dimension` (its scorecard column), `lens` (how it reasons), `opponents` (natural tensions), `default` (on the default
board), `guard: true` (the downside seat, always seated), `dissent: true` (seated on every full council to argue the
case nobody is making). Loaded by `app/src/kbos/runtime/council.py`.

| Seat | Owns |
|---|---|
| `strategy` | Is this the right bet, and how reversible is it? |
| `customer` | Do people actually want this, and is it growing? |
| `offer` | Will people pay, how much, and how do we close? |
| `attention` | Where does the attention come from, and is it underpriced? |
| `people` | Who does this, and what does it cost the owner's calendar? |
| `operations` | Can the business run this without the owner holding it together? |
| `money` | What does it do to cash, risk and long-term value? (guard) |
| `devils-advocate` | What is the strongest argument against where the room is heading? |
| `ceo-review` | Is this the version worth building, at the right size? (`--ship`, M45) |
| `eng-manager` | Is the design sound, simple, testable, and does it fit the code? (`--ship`) |
| `qa-lead` | How will this break, and how would we know first? (`--ship`) |
| `release-engineer` | Can this ship safely today and be undone in five minutes? (`--ship`) |

Private named lenses (a seat modelled on a public figure's published work, labelled a simulation) live in
`data/council/lenses/<slug>/lens.yaml`, made with `kbos council lens add`. Your default board and board mode:
`data/council/roster.json` (`kbos council board`).

## Work here (the contract)
- **Load:** this file, then the one file the task names. If the task is in a subfolder (`seats/`), read that folder's guide next and stop reading here.
- **Skip:** `../agents/`, `../policies/`, `../review/`, `../security/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
