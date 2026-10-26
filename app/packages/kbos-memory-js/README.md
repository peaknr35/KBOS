# kbos-memory (JS/TS)

Typed client + CLI for the KBOS memory API. The memory engine (admission policy, provenance, corrections,
token-bounded recall) runs in the Python server; this package lets any Node/Deno/Bun/browser app use it.

```bash
cd packages/kbos-memory-js && npm install && npm run build
export KBOS_URL=http://127.0.0.1:8787 KBOS_API_TOKEN=...   # token from .env
node dist/cli.js remember "Prefer metric units" --kind preference
node dist/cli.js recall "units"
```

```ts
import { KbosMemory } from "kbos-memory";
import OpenAI from "openai";

const mem = new KbosMemory({ url: "http://127.0.0.1:8787", token: process.env.KBOS_API_TOKEN });
const user = "Draft a reply to the landlord";
const system = "You are my assistant.\n" + (await mem.contextFor(user));   // ~600 tokens max, not your whole history
const reply = await new OpenAI().chat.completions.create({ model: "gpt-5.5", messages: [{ role: "system", content: system }, { role: "user", content: user }] });
await mem.observe(user);   // the policy keeps only durable things (preferences, facts, decisions, commitments)
```

Python equivalent: `from kbos.memory import Memory` (see `app/src/kbos/memory/CONTEXT.md`).
