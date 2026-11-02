"""The visible turn loop (docs/runtime.md). One worker task = one loop:

  load checkpoint → compile context → model proposes ONE action → validate (tool allowed? privacy? budget?)
  → approval if required → execute → record observation + event → checkpoint → continue / ask / finish
"""

from __future__ import annotations

import json
import re

from ..context import compile_context
from ..providers import ChatRequest
from ..tokens import count as count_tokens
from .codecheck import GATE_ROUNDS
from .codecheck import check as code_check
from .codecheck import feedback as code_feedback
from .ctx import NeedsInput, TaskCtx
from .schemas import WORKER_ROLES, coerce, validate

JSON_OBJ = re.compile(r"\{.*\}", re.S)
WRITE_RESERVE = 0.3   # share of a run's token budget kept back from research workers for the writer + verifier


def parse_action(text: str) -> dict | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    candidates = [text]
    m = JSON_OBJ.search(text)
    if m:
        candidates.append(m.group(0))  # model wrapped the JSON in prose
    for candidate in candidates:
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


def render_evidence(items: list[dict]) -> str:
    return "\n".join(f"[{e['id']}] {e['title']} ({(e.get('date') or '')[:10]}) {e['location']}\n{e['passage']}" for e in items)


def _still_owed(ctx) -> list[str]:
    """A team seat's declared files (task input `outputs`) not written yet; [] for everything else."""
    owed = ((ctx.task or {}).get("input") or {}).get("outputs") or []
    if not owed or getattr(ctx, "ephemeral", False):
        return []
    from ..tools.actions import missing_outputs
    return missing_outputs(ctx.svc, ctx.run["id"], owed)


def _observations(state: dict) -> str:
    if not state["observations"]:
        return ""
    parts = ["\n\n## Observations so far"]
    for i, o in enumerate(state["observations"], 1):
        parts.append(f"\n### Observation {i}: {o.get('label', '')}\n{o.get('content', '')}")
    return "\n".join(parts)


async def run_turn_loop(ctx: TaskCtx, task_text: str, output_shape: str, memory_query: str = "",
                        input_artifact_ids: list[str] | None = None) -> tuple[dict, list[dict]]:
    """Returns (validated stage output, evidence items collected by tools)."""
    svc = ctx.svc
    system, user, manifest = compile_context(ctx, task_text, output_shape, memory_query, input_artifact_ids)
    state = ctx.checkpoint or {"step": 0, "observations": [], "evidence": []}
    if state["step"] == 0 and not state.get("manifest_saved"):
        ctx.save_artifact("manifest", f"{ctx.role} context manifest", manifest)
        state["manifest_saved"] = True
    llm = svc.provider(ctx.provider_name, ctx.byok_key)
    max_steps = max(1, min(ctx.persona.max_steps, svc.settings.runtime.max_steps))

    # Resuming after the user answered a question or an approval
    answer = ctx.task.get("answer")
    pending = state.pop("pending", None)
    if pending and answer is not None:
        if pending["kind"] == "approval":
            if answer.strip().lower() in ("approve", "approved", "yes", "y", "ok"):
                ctx.emit("status", f"Approved: {pending['tool']}")
                await _execute(ctx, state, pending["tool"], pending["args"])
            else:
                state["observations"].append({"label": f"{pending['tool']} denied", "content": "The user denied this tool call. Continue without it."})
        else:
            state["observations"].append({"label": "User answered your question", "content": answer})

    final = None
    # workers stop while some budget is left, so the writer and verifier always get to run
    reserve = int((ctx.run.get("budget_tokens") or 0) * WRITE_RESERVE) if ctx.role in WORKER_ROLES else 0
    while state["step"] < max_steps:
        step = state["step"] + 1
        if ctx.budget_left() <= reserve:
            ctx.emit("status", "Budget exhausted — finishing with what I have")
            break
        last = step == max_steps
        owed = _still_owed(ctx) if step >= max_steps - 1 else []   # a team seat's files come before its final answer
        msg = user + _observations(state) + (
            f"\n\nYou still owe these files: {', '.join(owed)}. Write them NOW with write_output, one call per file, from "
            "what you already have (mark gaps as gaps); your final answer comes after." if owed else
            "\n\nThis is your LAST step: reply with a final answer now." if last else "")
        ctx.emit("step", f"Step {step}/{max_steps}: deciding next action", step=step)
        completion = await llm.complete(ChatRequest(messages=[{"role": "user", "content": msg}], system=system, model=ctx.model,
                                                    json_mode=True, max_tokens=3000, temperature=0.2,
                                                    cache_prefix=system[:manifest.get("cache_prefix_chars", 0)]))
        obs = _observations(state)
        ctx.add_usage(completion, {"instructions": count_tokens(system), "task": count_tokens(user), "observations": count_tokens(obs)})
        action = parse_action(completion.text)
        state["step"] = step
        if action is None:
            state["observations"].append({"label": "format error", "content": "Your reply was not a JSON object. Reply with exactly one JSON action."})
            ctx.save_checkpoint(state)
            continue
        if action.get("thought"):
            ctx.emit("step", str(action["thought"])[:300], step=step)
        if "final" in action:
            problems = _code_gate(ctx, state)            # M39: the code it wrote has to build before the answer counts
            if problems and state.get("gate_rounds", 0) < GATE_ROUNDS and not last:
                state["gate_rounds"] = state.get("gate_rounds", 0) + 1
                state["observations"].append({"label": "code check failed", "content": code_feedback(problems)})
                ctx.emit("status", f"Code check failed ({len(problems)} problem(s)): sending the errors back to fix")
                ctx.save_checkpoint(state)
                continue
            final = action["final"]
            if problems:
                ctx.emit("error", "Code still doesn't build: " + "; ".join(problems[:3]))
                if isinstance(final, dict):
                    final = {**final, "code_check": problems}
            break
        if "tool" not in action and "ask" not in action and set(action) - {"thought"}:
            final = {k: v for k, v in action.items() if k != "thought"}  # some models reply with the result itself, unwrapped
            break
        if action.get("ask"):
            state["pending"] = {"kind": "question", "question": str(action["ask"])}
            ctx.save_checkpoint(state)
            raise NeedsInput(str(action["ask"]))
        tool, args = action.get("tool"), action.get("args") or {}
        ok, reason = svc.tools.check(str(tool), ctx.persona.allowed_tools, run_id=(ctx.run or {}).get("id"))
        if not ok:
            state["observations"].append({"label": "tool refused", "content": reason})
            ctx.emit("status", f"Refused: {reason}")
        elif svc.tools.needs_approval(tool, args):
            state["pending"] = {"kind": "approval", "tool": tool, "args": args}
            ctx.save_checkpoint(state)
            ask = (f"Approve running this on your computer: `{str(args.get('command', ''))[:300]}`"   # "Approve…" = the dashboard's buttons
                   + (f" in {args['cwd']}" if args.get("cwd") else " (in your first synced folder)") + "? (approve / deny)"
                   if tool == "shell_run" else f"Approve {tool} with {json.dumps(args)[:300]}? (approve / deny)")
            raise NeedsInput(ask, kind="approval")
        else:
            await _execute(ctx, state, tool, args)
        ctx.save_checkpoint(state)

    output = coerce(ctx.role, final if final is not None else {}, goal=ctx.run.get("goal", ""))
    err = validate(ctx.role, output)
    if err:
        ctx.emit("status", f"Output needed repair: {err}")
    ctx.emit("check", f"structure check {'failed' if err else 'passed'}" + (f": {err}" if err else ""),
             tier="structure", passed=not err, detail=err or "")
    return output, state["evidence"]


WRITE_TOOLS = ("write_output", "file_write")


def _code_gate(ctx: TaskCtx, state: dict) -> list[str]:
    """The files this task wrote, checked like a compiler would (runtime/codecheck.py). [] = fine or nothing to check."""
    if not state.get("written"):
        return []
    try:
        return code_check(state["written"])
    except Exception:  # noqa: BLE001 - the gate must never break a task
        return []


async def _execute(ctx: TaskCtx, state: dict, tool: str, args: dict) -> None:
    short = ", ".join(f"{k}={str(v)[:60]}" for k, v in args.items() if k != "html")
    ctx.emit("tool", f"{tool}({short})", tool=tool, args={k: (v if k != "html" else f"<{len(str(v))} chars>") for k, v in args.items()})
    try:
        result = await ctx.svc.tools.tools[tool].fn(ctx.svc, args, ctx)
    except Exception as exc:  # noqa: BLE001 - tool failures become observations, not crashes
        state["observations"].append({"label": f"{tool} failed", "content": str(exc)[:500]})
        ctx.emit("error", f"{tool} failed: {str(exc)[:200]}", tool=tool)
        return
    new_items = []
    for ev in result.get("evidence") or []:
        item = {"id": f"S{len(state['evidence']) + 1}", **ev}
        state["evidence"].append(item)
        new_items.append(item)
        ctx.emit("source", item["title"][:120] or item["location"], **item)
    if result.get("path") and tool in WRITE_TOOLS:      # what the code gate checks at the end (M39)
        state.setdefault("written", []).append(str(result["path"]))
    if result.get("artifact"):
        state.setdefault("artifacts", []).append(result["artifact"])
        ctx.emit("artifact", result["summary"], **result["artifact"])
    content = result.get("content", "")
    if new_items:
        content = (content + "\n" if content else "") + render_evidence(new_items)
    state["observations"].append({"label": f"{tool} → {result.get('summary', '')}", "content": content[:6000]})
    ctx.emit("status", result.get("summary", f"{tool} done"))
