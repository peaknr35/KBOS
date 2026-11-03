"""Run the trust benchmark (M61) on another memory system, in its own environment.

    <compare-venv>/Scripts/python ops/benchmarks/run_compare.py mem0  [--model qwen2.5:7b-instruct] [--save]
    <compare-venv>/Scripts/python ops/benchmarks/run_compare.py letta [--save]
    <compare-venv>/Scripts/python ops/benchmarks/run_compare.py mem0 --check     # can it run here? (exit 3 + why if not)

Usually started by `ops/benchmarks/compare.py`, which runs every system and builds the side-by-side table (M69).
Before any case runs, `preflight` checks the package, Ollama, the model and the embedder (and Letta's server). If one
is missing it prints `NOT RUN: <why>` and exits 3: a system that can't run gets no number, never a made-up one.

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
import json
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

OLLAMA = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
EMBED = "nomic-embed-text"
LETTA = os.environ.get("LETTA_BASE_URL", "http://localhost:8283")
PACKAGES = {"mem0": ("mem0", "mem0ai"), "letta": ("letta_client", "letta-client")}
NOT_RUN = 3                                          # exit code: the system couldn't run here (the reason is printed)


def _get(url: str, timeout: float = 5.0) -> tuple[int, str]:
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:      # noqa: S310 - localhost services we were told about
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001 - any failure is "not reachable", with the reason
        return 0, f"{type(exc).__name__}: {exc}"


def preflight(system: str, model: str, ollama: str = OLLAMA, letta: str = LETTA, get=_get) -> str | None:
    """Why this system can't run here, or None. Checked before any case, so a half-set-up machine never produces
    a score that measures the setup instead of the system (Mem0 with a model too small stored nothing, M61)."""
    import importlib.util
    mod, pkg = PACKAGES[system]
    if importlib.util.find_spec(mod) is None:
        return f"{pkg} is not installed in this environment (python ops/benchmarks/compare.py --setup)"
    status, body = get(f"{ollama.rstrip('/')}/api/tags")
    if status != 200:
        return f"Ollama is not reachable at {ollama} ({body[:120]})"
    try:
        names = {m.get("name", "") for m in json.loads(body).get("models", [])}
    except ValueError:
        names = set()
    have = lambda want: any(n == want or n.startswith(want + ":") or n.split(":")[0] == want for n in names)  # noqa: E731
    for want in (model, EMBED):
        if not have(want):
            return f"the Ollama model {want} is not pulled (ollama pull {want})"
    if system == "letta":
        status, body = get(f"{letta.rstrip('/')}/v1/health/")
        if status != 200:
            return f"Letta's server is not reachable at {letta} (docker run -p 8283:8283 letta/letta; {body[:80]})"
    return None


class Mem0Adapter:
    def __init__(self, model: str):
        from mem0 import Memory
        from mem0.memory import telemetry
        if telemetry.MEM0_TELEMETRY:          # read once at import: if mem0 was imported before this file, it's on
            raise RuntimeError("Mem0 telemetry is on (mem0 was imported before run_compare set MEM0_TELEMETRY=False)")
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
        r = self.m.search(question, filters={"user_id": self.user})       # Mem0's own defaults (top_k 20, threshold 0.1)
        items = r.get("results", r) if isinstance(r, dict) else r
        return "\n".join(f"- {x.get('memory', '')}" for x in items)

    def close(self) -> None:
        self._tmp.cleanup()


class LettaAdapter:
    """Letta (MemGPT) through its local server (`letta server`). One agent per case; what the agent holds in core
    memory plus an archival search for the question is what it would hand its model."""

    def __init__(self, model: str, base_url: str = LETTA):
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
            hits = getattr(arch, "results", None) or []                     # letta-client 1.12: .results[].content
            arch_text = "\n".join(getattr(p, "content", None) or getattr(p, "text", "") for p in hits)
        except Exception:  # noqa: BLE001 - archival search is optional
            arch_text = ""
        return f"{core}\n{arch_text}"

    def close(self) -> None:
        self.reset()


def wiring() -> None:
    """Swap Mem0's model and embedder for deterministic stand-ins (an echo that keeps each message, a hashed bag of
    words), so the real library, its local vector store, add and search can be checked in seconds with no Ollama.
    It proves the adapter works with the installed Mem0; it is not a score and is never saved."""
    import hashlib
    import re

    import mem0.memory.main as mm

    class Echo:
        def generate_response(self, messages, **k):
            part = messages[-1]["content"].split("## New Messages", 1)[-1].split("\n## ", 1)[0].strip()
            try:
                said = [m["content"] for m in json.loads(part) if m.get("role") == "user"]
            except (ValueError, TypeError, AttributeError):
                said = re.findall(r"^user:\s*(.+)$", part, re.M)
            return json.dumps({"memory": [{"text": x} for x in said]})

    class Hashed:
        def embed(self, text, memory_action=None):
            v = [0.0] * 768
            for w in re.findall(r"[a-z]+", text.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 768] += 1.0
            return v

        def embed_batch(self, texts, memory_action="add"):
            return [self.embed(t) for t in texts]

    mm.LlmFactory.create = staticmethod(lambda *a, **k: Echo())
    mm.EmbedderFactory.create = staticmethod(lambda *a, **k: Hashed())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("system", choices=["mem0", "letta"])
    ap.add_argument("--model", default="qwen2.5:7b-instruct")
    ap.add_argument("--split", default="all", choices=["all", "dev", "heldout"])
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="only the first N cases (a smoke run)")
    ap.add_argument("--check", action="store_true", help="only check that it can run here, then exit")
    ap.add_argument("--wiring", action="store_true", help="mem0 only: check the adapter against the installed library "
                                                         "with a stand-in model (no Ollama, not a score, never saved)")
    a = ap.parse_args()
    if a.wiring:
        if a.system != "mem0":
            sys.exit("--wiring is for mem0 (Letta's server holds the model, so its wiring needs the server)")
        wiring()
        ad = Mem0Adapter("stand-in")
        try:
            r = T.run(ad, T.load("dev")[: a.limit or 5])
        finally:
            ad.close()
        kept = sum(bool(c["returned"].strip()) for c in r["cases"])
        if not kept:
            sys.exit(f"WIRING FAILED: Mem0 stored nothing in {len(r['cases'])} cases; the adapter or this Mem0 version changed")
        print(f"WIRING OK: Mem0 {__import__('importlib.metadata').metadata.version('mem0ai')} stored and returned "
              f"memories in {kept} of {len(r['cases'])} cases (stand-in model: not a score, not saved)")
        return
    why = preflight(a.system, a.model)
    if why:
        print(f"NOT RUN: {why}")
        sys.exit(NOT_RUN)
    if a.check:
        print(f"OK: {a.system} can run here with {a.model} and {EMBED}")
        return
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
        if a.limit or a.split != "all":                # a partial run is a smoke test, never a published row
            print("not saved: --save needs the full run (no --limit, --split all)")
        else:
            print("saved", T.save(r, a.system, {"version": version, "model": a.model, "embedder": EMBED, "via": "ollama"}))


if __name__ == "__main__":
    main()
