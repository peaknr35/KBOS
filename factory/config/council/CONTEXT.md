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
