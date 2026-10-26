#!/usr/bin/env node
// kbos-memory CLI — add or search memories from any terminal that can reach your KBOS server.
//   KBOS_URL=http://127.0.0.1:8787 KBOS_API_TOKEN=... kbos-memory remember "Prefer metric units" --kind preference
//   kbos-memory recall "units"      kbos-memory list      kbos-memory forget mem_123      kbos-memory today
import { KbosMemory, type MemoryKind } from "./index.js";

const args = process.argv.slice(2);
const flag = (name: string) => {
  const i = args.indexOf(`--${name}`);
  if (i === -1) return undefined;
  const v = args[i + 1];
  args.splice(i, 2);
  return v;
};
const kind = (flag("kind") || "note") as MemoryKind;
const mem = new KbosMemory({ url: process.env.KBOS_URL, token: process.env.KBOS_API_TOKEN });
const [cmd, ...rest] = args;
const text = rest.join(" ");

async function main() {
  switch (cmd) {
    case "remember": {
      const d = await mem.remember(text, kind);
      console.log(`${d.action}: ${d.memory_id ?? ""} ${d.reason}`);
      break;
    }
    case "observe":
      for (const d of await mem.observe(text)) console.log(`${d.action} [${d.kind}] ${d.content}`);
      break;
    case "recall": {
      const p = await mem.recall(text);
      console.log(p.text || "(nothing relevant)");
      console.error(`\n≈ ${p.tokens} tokens`);
      break;
    }
    case "list":
      for (const m of await mem.list(rest[0] || "active")) console.log(`${m.id}  [${m.kind}] ${m.content}`);
      break;
    case "correct":
      console.log((await mem.correct(rest[0], rest.slice(1).join(" "))).memory_id);
      break;
    case "forget":
      await mem.forget(rest[0], rest.includes("--purge"));
      console.log("forgotten");
      break;
    case "today": {
      const b = await mem.today();
      console.log(`${b.date}\nSuggested focus: ${b.suggested_focus}`);
      for (const t of b.open_threads) console.log(`  • ${t.content}`);
      break;
    }
    default:
      console.log("usage: kbos-memory <remember|observe|recall|list|correct|forget|today> [text] [--kind preference]");
      process.exit(cmd ? 1 : 0);
  }
}

main().catch((e) => {
  console.error(`error: ${e.message}`);
  process.exit(1);
});
