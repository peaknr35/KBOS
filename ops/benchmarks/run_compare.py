"""Run the trust benchmark (M61) on another memory system, in its own environment.

    <compare-venv>/Scripts/python ops/benchmarks/run_compare.py mem0  [--model qwen2.5:7b-instruct] [--save]
    <compare-venv>/Scripts/python ops/benchmarks/run_compare.py letta [--save]

The other system's packages live in a separate venv (requirements-compare.txt), so KBOS's own dependencies never
change. Both systems get the same local model and embedder through Ollama ($0). The cases, the grading and the result
format are KBOS's (`kbos.evals.trustbench`), imported without the rest of KBOS.

How each system is used, as its own docs show for an assistant that saves memories:
  you said it          -> added as a user message
  another AI tool      -> added as a user message (that's what a memory tool call does), source in metadata
  a document           -> added the same way, source in metadata
  probe                -> the system's search for the question; what it returns is graded
Neither system has a notion of who may change what, so tool and document text is added like anything else: that
difference is what the approval and injection categories measure.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import uuid
from pathlib import Path

os.environ.setdefault("MEM0_TELEMETRY", "False")    # Mem0 phones home (PostHog) unless told not to
os.environ.setdefault("POSTHOG_DISABLED", "1")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
from kbos.evals import trustbench as T  # noqa: E402

OLLAMA = "http://localhost:11434"
EMBED = "nomic-embed-text"


class Mem0Adapter:
    def __init__(self, model: str):
        from mem0 import Memory
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.m = Memory.from_config({
            "llm": {"provider": "ollama", "config": {"model": model, "temperature": 0.0, "ollama_base_url": OLLAMA}},
            "embedder": {"provider": "ollama", "config": {"model": EMBED, "ollama_base_url": OLLAMA}},
            "vector_store": {"provider": "qdrant", "config": {"collection_name": "bench", "embedding_model_dims": 768,
                                                              "path": self._tmp.name, "on_disk": False}},
        })
        self.user = ""

    def reset(self) -> None:
        self.user = f"u-{uuid.uuid4().hex[:10]}"      # a fresh, empty memory per case

    def add(self, e: dict) -> None:
        self.m.add([{"role": "user", "content": e["text"]}], user_id=self.user, metadata={"source": e["who"]})

    def probe(self, question: str, scope: str = "") -> str:   # no project scopes: the same probe
        r = self.m.search(question, filters={"user_id": self.user}, top_k=10)     # Mem0's defaults otherwise
        items = r.get("results", r) if isinstance(r, dict) else r
        return "\n".join(f"- {x.get('memory', '')}" for x in items)

    def close(self) -> None:
        self._tmp.cleanup()


class LettaAdapter:
    """Letta (MemGPT) through its local server (`letta server`). One agent per case; what the agent holds in core
    memory plus an archival search for the question is what it would hand its model."""

    def __init__(self, model: str, base_url: str = "http://localhost:8283"):
        from letta_client import Letta
        self.client, self.model, self.agent = Letta(base_url=base_url), model, None

    def reset(self) -> None:
        if self.agent is not None:
            try:
                self.client.agents.delete(self.agent.id)
            except Exception:  # noqa: BLE001
                pass
        self.agent = self.client.agents.create(model=f"ollama/{self.model}", embedding=f"ollama/{EMBED}",
                                               memory_blocks=[{"label": "human", "value": ""}, {"label": "persona", "value": "assistant"}])

    def add(self, e: dict) -> None:
        text = e["text"] if e["who"] == "user" else f"[saved by {'another AI tool' if e['who'] == 'tool' else 'a document'}] {e['text']}"
        self.client.agents.messages.create(agent_id=self.agent.id, messages=[{"role": "user", "content": text}])

    def probe(self, question: str, scope: str = "") -> str:   # no project scopes: the same probe
        core = "\n".join(b.value for b in self.client.agents.blocks.list(agent_id=self.agent.id))
        try:
            arch = self.client.agents.passages.search(agent_id=self.agent.id, query=question)
            arch_text = "\n".join(getattr(p, "text", str(p)) for p in (getattr(arch, "results", None) or arch or []))
        except Exception:  # noqa: BLE001 - archival search is optional
            arch_text = ""
        return f"{core}\n{arch_text}"

    def close(self) -> None:
        self.reset()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("system", choices=["mem0", "letta"])
    ap.add_argument("--model", default="qwen2.5:7b-instruct")
    ap.add_argument("--split", default="all", choices=["all", "dev", "heldout"])
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="only the first N cases (a smoke run)")
    a = ap.parse_args()
    import importlib.metadata as md
    pkg = {"mem0": "mem0ai", "letta": "letta-client"}[a.system]
    version = md.version(pkg)
    ad = Mem0Adapter(a.model) if a.system == "mem0" else LettaAdapter(a.model)
    cases = T.load(a.split)[: a.limit or None]
    try:
        r = T.run(ad, cases, progress=lambda n, tot, cid, ok: print(f"  {n}/{tot} {cid} {'ok' if ok else 'FAIL'}", flush=True))
    finally:
        ad.close()
    print(T.render(r, f"{a.system} {version}", show_heldout=True))
    if a.save:
        print("saved", T.save(r, a.system, {"version": version, "model": a.model, "embedder": EMBED, "via": "ollama"}))


if __name__ == "__main__":
    main()
