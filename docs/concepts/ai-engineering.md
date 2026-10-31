# Engineering KBOS like an AI engineer: cache, measure, script, prove, justify

Five habits of good AI engineering, built into KBOS (M50–M53). Each one is measured on your own data, never taken
from a leaderboard.

## 1. Context engineered for the cache
Every model call costs input and output tokens. Providers can reuse the start of a prompt they've seen before
(Anthropic when asked, OpenAI automatically), but only if that start is identical every time.
- KBOS's prompts now start with the parts that never change (its rules, your profile, a worker's role, contract, tool
  list and output shape) and put what changes per question (lessons for it, memory, evidence) after.
- For Anthropic, that stable part is sent as its own block marked for caching.
- Each call records the tokens served from cache and, if you set cached prices in `settings.toml`, the dollars saved:
  in the brain's context ledger and as "From cache" in its stats. Without a cached price, no saving is claimed.

## 2. Intelligence per dollar, words per task
`kbos eval compare --models "a,b,c"` runs the same offline suite on each model (it refuses models your privacy level
blocks, asks `--yes` for paid ones and stops at your daily cap). `kbos models` then shows:
- per model: pass rate, cost per task, **pass rate per dollar**, **output tokens per task**, latency;
- per role (chat, writer, coder…), from your last 30 days: calls, output tokens per call, cost, and your 👍 rate;
- the **best value**: the cheapest model within 5 points of the best pass rate you measured. A cloud model with no
  price set never looks free. `kbos models use <role> <provider/model>` applies it; nothing switches by itself.

## 3. Code mode for agents
Pasting every tool's description into a prompt wastes tokens; so does passing every intermediate result back.
- `find_tools(query)`: an agent with a catalog (connectors, plugins) sees one line instead of the catalog and asks for
  what it needs. On a typical KBOS, 14 connector tools take ~1,800 tokens listed in full; `find_tools` takes ~40.
- `run_tool_script(code)`: the agent writes a short script that calls tools (`kbos.<tool>(arg=value)`); it runs in the
  sandbox, each call goes back through a guarded gateway with a one-time token, and only what it prints returns.
  Scripts can't call tools that need your approval or touch the computer, and stop at 20 calls / 30 s. It needs the
  sandbox to reach KBOS (`[sandbox] gateway_url`, set for you in Docker compose); `kbos doctor` says whether it's on.

## 4. Prompt evals and small models, only with proof
- `kbos eval prompts`: pass rate per prompt group (chat, agents, memory) and which groups changed since the last run;
  `kbos eval gate` fails when a changed group scores lower on its own cases.
- Every chat-intent and memory-gate decision is logged with what you did next ("Search my notes" means the intent was
  wrong; 👍 means right; approving or forgetting a proposed memory judges the gate).
- `kbos lab tasks` compares the rules with a small local model on those labels; `kbos lab promote intent` switches
  only if the model is clearly better (+5 points) and fast enough. It needs about 80 labelled decisions first.

## 5. Draw the architecture, justify every part
`kbos architecture` writes `docs/architecture/map.md`: a diagram of KBOS's parts from the imports between them, and
for each part the decision records and milestones that explain it. Parts with no written reason are flagged (by
`kbos architecture --check` and the structure check), never given an invented one.
