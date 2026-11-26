"""`kbos` commands: remote, notify, nudges, listen, voice, failures, review, pitch, log, connect (every harness), NotebookLM, computer access, settings edits.

Moved from cli/main.py unchanged (2026-11-11). main.py builds the parser and re-exports these."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from ...logging_setup import setup_logging


def _svc():
    """The services, looked up in main at call time (tests replace `kbos.cli.main._svc`)."""
    from .. import main
    return main._svc()


def cmd_remote(a):
    from ...config import load_settings
    from ...paths import settings_file
    from ..remote import run_remote
    sys.exit(run_remote(a.action, load_settings(), settings_file()))


def cmd_notify(a):
    from ... import notify
    svc = _svc()
    if not notify.enabled(svc.settings):
        sys.exit("Alerts are off: they need TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID (or [notify] chat) in .env, "
                 "and [notify] telegram not set to off.")
    if a.action == "test":
        notify.test_message(svc)
        print("Sent a test message to your Telegram chat.")
    else:
        r = notify.pass_once(svc, notify.client(svc.settings))
        print(f"sent {r['sent']} alert(s), marked {r['settled']} handled")


def cmd_nudges(a):
    """What KBOS said on its own (M47): list, run one pass, or answer one."""
    from ... import proactive as P
    svc = _svc()
    if a.action == "run":
        tg = None
        from ... import notify
        if notify.enabled(svc.settings):
            tg = notify.client(svc.settings)
        r = P.pass_once(svc, tg=tg)
        print("off: [proactive] on = false" if r.get("off") else
              f"found {r['offered']} new · said {r['said']} · held {r['held']} for the digest" + (" · sent a digest" if r["digest"] else ""))
    elif a.action in P.VERBS:
        if not a.id:
            sys.exit(f"kbos nudges {a.action} <id>")
        try:
            n = P.act(svc, int(a.id), a.action, a.index)
        except (P.NudgeError, ValueError) as exc:
            sys.exit(str(exc))
        print(f"{a.action}: {n['title']}" + (f"\n\n{n['body']}" if a.action == "do" and n.get("body") else ""))
        return
    shown = P.listing(svc.db.conn, ("shown", "later", "held") if a.all else ("shown", "later"))
    if not shown:
        print("Nothing to say right now.")
    for n in shown:
        flag = "!" if n["urgent"] else ("·" if n["status"] != "held" else "…")
        acts = " | ".join(f"{x.get('label')}" for x in n["actions"] if not x.get("done"))
        print(f"{flag} [{n['id']}] {n['title']}" + (f"  ({n['status']})" if n["status"] != "shown" else "")
              + (f"\n    {acts}  →  kbos nudges do {n['id']}" if acts else ""))


def cmd_listen(a):
    """A wake word on this PC (M48): hears only the phrase, then one turn goes to KBOS."""
    from ...config import secret
    from ...voice.listen import run
    svc = _svc()
    url = a.url or f"http://127.0.0.1:{svc.settings.server.port}"
    try:
        run(url, secret("KBOS_API_TOKEN"), a.phrase or svc.settings.voice.wake_phrase, a.threshold)
    except KeyboardInterrupt:
        print("Stopped listening.")


def cmd_voice(a):
    """Voice (M48): what's installed and in flight, or measure an engine on your recordings."""
    from ...voice import ledger as L
    from ...voice.speech import available
    svc = _svc()
    if a.action == "compare":
        from ...voice.compare import compare
        if not a.folder:
            sys.exit("kbos voice compare <folder>   (audio files + a same-name .txt with what you said, optional .op)")
        from ...voice.compare import compare_all
        from ...voice.live import LiveRefused
        from ...voice.speech import SpeechUnavailable
        try:
            reports = compare_all(svc, a.folder) if a.engine == "all" else [compare(svc, a.folder, a.engine)]
        except (ValueError, OSError, LiveRefused, SpeechUnavailable) as exc:
            sys.exit(str(exc))
        for r in reports:
            if r.get("refused"):
                print(f"{r['engine']}: not measured, {r['refused']}")
                continue
            for x in r["rows"]:
                print(f"  {x['file']:<28} wer {x['wer'] if x['wer'] is not None else '-':<6} {x['ms']:>6} ms  op {x['op']}"
                      + ("" if x["op_ok"] is None else (" ✓" if x["op_ok"] else " ✗")) + f"  · {x['heard'][:70]}")
            print(f"{r['engine']}: word error rate {r['wer']}, {r['ms']} ms per recording, operations right {r['op_accuracy']}")
        return
    sp = available()
    print(f"voice {'on' if svc.settings.voice.on else 'off'} · engine {svc.settings.voice.engine} · "
          f"hearing {'yes' if sp['stt'] else 'no'} · speaking {'yes' if sp['tts'] else 'no (the dashboard uses the browser voice)'}")
    if sp["install"]:
        print(f"  to add local speech: {sp['install']}")
    if svc.settings.voice.engine == "gemini_live":
        from ...voice.live import refuse
        why = refuse(svc)
        print(f"  cloud voice: {'ready (' + svc.settings.voice.live_model + ')' if not why else 'off, ' + why}")
    for t in L.live(svc.db.conn):
        print(f"  … [{t['id']} v{t['version']}] {t['objective'].splitlines()[0][:90]}")
    for t in L.deliverable(svc.db.conn):
        print(f"  ✓ ready: {t['objective'].splitlines()[0][:90]}")


def cmd_failures(a):
    """The mistake log (M54): list, add one by hand, promote repeats to rules, or link rows to a rule you wrote."""
    from ...memory.procedural import failures as F
    svc = _svc()
    conn = svc.db.conn
    if a.action == "add":
        if not (a.task and (a.did or a.should)):
            sys.exit('kbos failures add --task "..." --did "..." --should "..." [--severity 1-5] [--category ...] [--fix ...]')
        try:
            r = F.record(conn, a.task, a.did, a.should, agent=a.agent, category=a.category, severity=a.severity,
                         caught_by=a.caught_by, fix=a.fix, client=a.client)
        except F.FailureError as exc:
            sys.exit(str(exc))
        if r is None:
            sys.exit("the mistake log needs the latest database: restart KBOS once (migration 0031)")
        print(f"logged (seen {r['seen']}x)" + ("  → a repeat: it becomes a proposed rule at the next sleep, or now with "
                                               "`kbos failures weekly`" if r["seen"] >= F.REPEAT else ""))
    elif a.action == "weekly":
        made = F.promote(svc)
        if not made:
            print("No repeats or severe one-offs. Nothing to promote.")
        for m in made:
            print(f"{m['rule_id']}: seen {m['seen']}x, severity {m['severity']} → proposed lesson {m['lesson_id']} · draft eval {m['case']}")
    elif a.action == "resolve":
        if not (a.key and a.rule):
            sys.exit("kbos failures resolve --key <key> --rule R-NNN")
        print(f"linked {F.resolve(conn, a.key, a.rule)} row(s) to {a.rule}")
    else:
        found = F.listing(conn, open_only=a.open)
        if not found:
            print("No mistakes logged" + (" that aren't a rule yet." if a.open else " yet."))
        for f in found:
            print(f"[{f['id']}] sev {f['severity']} · {f['category']} · {f['agent'] or '-'} · {f['created_at'][:10]}"
                  + (f" · {f['rule_id']}" if f["rule_id"] else "") + f"\n    task: {f['task'][:90]}\n    did: {f['did'][:90]}"
                  + (f"\n    should: {f['should'][:90]}" if f["should"] else ""))


def cmd_review(a):
    """An AI review of your diff that fails closed (M54). Exit 1 when it blocks: the pre-push hook relies on that."""
    from ...review import core
    from ...review import run as R
    if a.install_hook:
        f = R.install_hook(sys.argv[0] if sys.argv[0].lower().endswith((".exe", "kbos")) else "kbos")
        print(f"installed {f}: every push is reviewed first (skip once with git push --no-verify)")
        return
    if a.sign_off:
        files = core.sensitive(core.changed(R.spec_for(push=True)))
        print("Sensitive files in this push:\n  " + ("\n  ".join(files) or "(none)"))
        for line in core.CHECKLIST:
            if input(f"  {line}? [y/N] ").strip().lower() not in ("y", "yes"):
                sys.exit("Not signed off.")
        R.sign(R.head())
        print(f"Signed off {R.head()[:10]}.")
        return
    svc = _svc()
    r = R.review(svc, staged=a.staged, rng=a.range, push=a.push)
    print(r["report"])
    if r["sensitive"]:
        print("\nSensitive files: " + ", ".join(r["sensitive"]) + ("" if r.get("signed") else "  (needs `kbos review --sign-off` before a push)"))
    if r["blocks"]:
        sys.exit(1)


def cmd_pitch(a):
    """A pitch for one person from your proof folder, data/next-yes/ (M55)."""
    import asyncio

    from ... import pitch as P
    from ...config import load_settings
    folder = load_settings().next_yes_dir
    if P.seed(folder):
        print(f"Created {folder} from the template. Fill me.md and one work/ file first (factory/playbooks/next-yes.md).")
    r = P.check(folder, a.may_name)
    if a.check or not a.who:
        print(f"{len(r['claims'])} claim(s), {len(r['usable'])} usable in a pitch "
              f"({'PUBLIC, NO NAMES, ASK FIRST' if a.may_name else 'PUBLIC and NO NAMES'}; PRIVATE never):")
        for c in r["usable"]:
            print(f"  [{c.how}] {c.text}" + (f": {c.number}" if c.number else ""))
        print("Gaps:\n  " + ("\n  ".join(r["gaps"]) or "none found"))
        return
    try:
        out = asyncio.run(P.build(_svc(), folder, a.who, a.kind, a.ask, a.opportunity, a.may_name, a.provider))
    except Exception as exc:  # noqa: BLE001 - a missing model or file, said plainly
        sys.exit(f"Couldn't write the pitch: {exc}\n`kbos doctor` checks your model setup.")
    print(f"Saved {out['path']} ({len(out['used'])} claim(s) used). Read it before you send it.")
    if out["unbacked"]:
        print("Check these numbers, they aren't in your folder: " + ", ".join(out["unbacked"]))
    if out["overclaims"]:
        print("Check these words, your folder can't back them up: " + ", ".join(out["overclaims"]))
    if out["gaps"]:
        print("Gaps:\n  " + "\n  ".join(out["gaps"]))


def cmd_log(a):
    from ...memory.reports.daily_log import write_daily_log
    r = write_daily_log(_svc(), a.day if a.day and a.day != "today" else None)
    print(f"wrote {r['path']}: {r['finished']} finished, {r['waiting']} waiting on you, ${r['cost_usd']:.2f}")


def harness_names() -> tuple[str, ...]:
    from ...connectors.harness import NAMES
    return NAMES


def _connect_harness(a) -> None:
    """kbos connect cursor|codex|windsurf|claude-desktop|gemini|vscode [--hook] [--remove] [--yes], or --all: show the
    change, ask y/N, keep a .bak, write (connectors/harness.py)."""
    from ...connectors import harness as H
    if a.all:
        targets = H.installed()
        if not targets:
            print("None of Cursor, Codex, Windsurf, Claude Desktop, Gemini CLI or VS Code is installed here (no config folder).")
            return
    else:
        targets = [H.tools()[a.action]]
    changes, notes = [], []
    guard = getattr(a, "guard", False)
    if guard and not a.remove:
        print("The guard checks each AI action before it runs and BLOCKS reading secret files (.env, keys, tokens), "
              "changing KBOS's own engine from a session working elsewhere, and one company's folder reaching into "
              "another's ([guard] isolate in settings.toml). Everything else goes on to the tool's own rules.")
    for t in targets:
        if a.hook and not t.hook_kind:
            notes.append(f"{t.label} has no hooks or rules file; the kbos MCP server's instructions already ask it to recall.")
        if guard and t.hook_kind not in H.GUARD_KINDS:
            notes.append(f"{t.label}: no blocking hook KBOS can write yet, so no guard there.")
        changes += H.plan(t, hook=a.hook, remove=a.remove, guard=guard)
    for n in notes:
        print(n)
    if not changes:
        print("nothing to change: " + ("no KBOS entries found" if a.remove else "already connected") + f" ({', '.join(t.label for t in targets)})")
        return
    for c in changes:
        print(c.diff() or f"{c.path}: delete")
    if not a.yes and input(f"Write {len(changes)} file(s)? A .bak copy of each is kept. [y/N] ").strip().lower() not in ("y", "yes"):
        print("nothing written")
        return
    H.apply(changes)
    done = sorted({c.tool for c in changes})
    if a.remove:
        print(f"removed {'the KBOS guard' if guard else 'KBOS'} from: {', '.join(done)}")
        return
    if guard:
        print(f"guard on: {', '.join(done)}. Restart the tool"
              + (" (Codex asks you to trust the new hook once: /hooks)" if "codex" in done else "")
              + ". Off for one session: KBOS_GUARD=off. Undo: kbos connect "
              + (a.action if not a.all else "--all") + " --guard --remove")
        return
    print(f"connected: {', '.join(done)}. Restart the tool, then ask: \"Use kbos to recall what I decided about X.\""
          + ("" if a.hook else f"  Session brief too: kbos connect {a.action if not a.all else '--all'} --hook")
          + (" · Codex asks you to trust the new hooks once (/hooks)." if a.hook and "codex" in done else "")
          + f"  Undo: kbos connect {a.action if not a.all else '--all'} --remove")


def cmd_connect(a):
    from ...config import ConnectorCfg
    from ... import connectors as C
    from ...connectors.client import ConnectorError
    if a.all or a.action in harness_names():                       # every other AI harness: no database needed
        try:
            return _connect_harness(a)
        except (OSError, ValueError) as exc:
            sys.exit(str(exc))
    svc = _svc()
    s = svc.settings
    try:
        if a.action == "list":
            rows = C.status(s)
            if not rows:
                print("No connectors yet. `kbos connect import` (from Claude) or `kbos connect add <name> --url … | --command …`")
            for r in rows:
                state = r["blocked"] or r["error"] or ("ok" if r["checked_at"] else "not tested")
                print(f"{r['name']:<18} {r['transport']:<5} {r['tools']:>3} tools ({r['read_only_tools']} read-only) · "
                      f"{r['resources']} resources · {'sync' if r['sync'] else 'no sync'} · {state}")
        elif a.action == "add":
            cfg = ConnectorCfg(name=a.name, transport="http" if a.url else "stdio", url=a.url or "", command=a.command or "",
                               args=a.arg or [], env_keys=a.env or [], headers=dict(h.split("=", 1) for h in a.header or []),
                               approval="all" if a.ask_always else "auto", desktop=a.desktop, local=True if a.local else None,
                               sync_resources=["*"] if a.sync_resources else [])
            C.add(s, cfg)
            print(f"added {cfg.name}; testing…")
            info = asyncio.run(C.test(s, cfg.name))
            print(f"{cfg.name}: {len(info['tools'])} tools, {len(info['resources'])} resources")
        elif a.action == "remove":
            C.remove(s, a.name)
            print(f"removed {a.name}")
        elif a.action in ("on", "off"):
            C.update(s, a.name, enabled=a.action == "on")
            print(f"{a.name} {'on' if a.action == 'on' else 'off'}")
        elif a.action == "test":
            info = asyncio.run(C.test(s, a.name))
            print(f"{a.name}: " + (info.get("detail") or f"{len(info['tools'])} tools, {len(info['resources'])} resources"))
        elif a.action == "tools":
            info = C.cached(s, a.name) or asyncio.run(C.test(s, a.name))
            for t in C.offered(C.get(s, a.name), info):
                kind = ("read-only" if t["server_read_only"] else "read-only (you)") if t["read_only"] else "asks you"
                print(f"  {C.tool_name(a.name, t['name']):<40} {kind:<15}  {t['description'][:80]}")
            for r in info["resources"]:
                print(f"  resource {r['uri']}  {r['name']}")
        elif a.action == "sync":
            from ...connectors.sync import sync
            r = asyncio.run(sync(svc, a.name))
            got = r.get("got") or (f"{r['notebooks']} notebooks · {r['sources']} sources" + (f" ({r['skipped']} over the cap)" if r["skipped"] else "")
                                   if "notebooks" in r else f"{r['resources']} resources · {r['tools']} tool results")
            print(f"{a.name}: {got} · {r['updated']} changed" + (f" · errors: {'; '.join(r['errors'])}" if r["errors"] else ""))
        elif a.action == "notebooklm":
            from ...connectors import notebooklm
            r = asyncio.run(notebooklm.connect(s, a.command))
            print(f"! {r['warning']}")
            if r["error"]:
                sys.exit(f"added notebooklm, but it didn't answer: {r['error']}")
            print(f"notebooklm: {r['tools']} tools ready" + (f" (missing: {', '.join(r['missing'])})" if r["missing"] else "")
                  + ".  Next: kbos connect sync notebooklm  ·  kbos notebook list")
        elif a.action == "gmail":
            from ...connectors import gmail
            cfg = gmail.connect(s, a.account or "personal")
            info = asyncio.run(C.test(s, gmail.NAME))
            print(f"gmail: {info['detail']} (read-only).  Next: kbos connect sync gmail  (first run reads "
                  f"{gmail.opts(cfg)['first_run_days']} days, up to {gmail.opts(cfg)['max_threads']} threads a run)")
        elif a.action == "claude-code" and a.plugin:                 # the KBOS Claude Code plugin (you install it with /plugin)
            from ...connectors import claude_plugin
            r = claude_plugin.build(hooks=a.hooks)
            hooks = "included" if r["hooks"] else "not included" + (
                " (already in ~/.claude/settings.json, so nothing runs twice)" if a.hooks == "auto" else "")
            print(f"built the KBOS plugin in {r['plugin']}\n  skills ({len(r['skills'])}): {', '.join(r['skills'])}\n"
                  f"  MCP server: {r['mcp'] if r['mcp_included'] else 'not included (Claude Code already has a kbos server)'}"
                  f"\n  hooks: {hooks}")
            print("Nothing in your Claude config was changed. In Claude Code, run:")
            for line in r["install"]:
                print(f"  {line}")
            print("Rebuild after kbos update or a moved folder: kbos connect claude-code --plugin")
        elif a.action == "claude-code" and getattr(a, "capture", False):   # M73 part 4: save sessions, process later
            from ...connectors import claude_code
            target = claude_code.CLAUDE_HOME / "settings.json"
            if a.remove:
                print(f"removed session capture from {target}" if claude_code.remove_capture(target) else "session capture wasn't on")
                return
            print("When a Claude Code session ends or compacts, this saves YOUR messages from it (never the assistant's, never "
                  "tool output), with secrets redacted, to the KBOS inbox. Later, KBOS turns them into memory proposals you "
                  f"review (kbos memory review). It adds SessionEnd and PreCompact hooks to {target}:\n"
                  + json.dumps(claude_code.capture_entry(), indent=2))
            if not a.yes and input("Turn session capture on? [y/N] ").strip().lower() not in ("y", "yes"):
                print("nothing written")
                return
            claude_code.install_capture(target)
            print("on: sessions are saved when they end. Process now: kbos inbox process. Off: kbos connect claude-code --capture --remove")
        elif a.action == "claude-code" and getattr(a, "guard", False):   # M73 part 1: the guard, opt-in on its own
            from ...connectors import claude_code
            target = claude_code.CLAUDE_HOME / "settings.json"
            if a.remove:
                print(f"removed the KBOS guard from {target}" if claude_code.remove_guard(target) else "the KBOS guard wasn't installed")
                return
            print("The guard checks each AI action before it runs and BLOCKS three things: reading secret files (.env, keys,\n"
                  "tokens), changing KBOS's own engine from a session working elsewhere, and reaching from one company's\n"
                  "folder into another's ([guard] isolate in settings.toml). Everything else goes on to Claude Code's own\n"
                  f"permission rules unchanged. This adds a PreToolUse hook to {target} (the rest of the file is kept):\n"
                  + json.dumps(claude_code.guard_entry(), indent=2))
            if not a.yes and input("Turn the guard on? [y/N] ").strip().lower() not in ("y", "yes"):
                print("nothing written")
                return
            claude_code.install_guard(target)
            print("installed: new Claude Code sessions run the KBOS guard. Off for one session: KBOS_GUARD=off. "
                  "Remove: kbos connect claude-code --guard --remove")
        elif a.action == "claude-code" and (a.hook or a.remove):     # M66: the session-start hook
            from ...connectors import claude_code
            target = claude_code.CLAUDE_HOME / "settings.json"
            if a.remove:
                print(f"removed the KBOS hooks from {target}" if claude_code.remove_hook(target) else "no KBOS hook was installed")
                return
            print(f"This adds a SessionStart hook and a UserPromptSubmit hook (the observer, log-only until it earns "
                  f"speaking) to {target} (the rest of the file is kept):\n" + json.dumps(claude_code.hook_entry(), indent=2))
            if not a.yes and input("Write it? [y/N] ").strip().lower() not in ("y", "yes"):
                print("nothing written")
                return
            claude_code.install_hook(target)
            print("installed: new Claude Code sessions start with your KBOS brief (try: kbos context); the observer logs what it would "
                  "offer (kbos observer status). Undo: kbos connect claude-code --remove")
        elif a.action == "claude-code":
            from ...connectors import claude_code
            claude_code.connect(s, a.name or "")
            info = asyncio.run(C.test(s, claude_code.NAME))
            fine, what, fix = claude_code.retention()
            print(f"claude-code: {info['detail']}.  Next: kbos connect sync claude-code" + ("" if fine else f"\n! {what}: {fix}"))
        elif a.action == "import":
            from ...connectors.importer import apply, preview
            rows = preview(s)
            if not rows:
                print("No MCP servers found in your Claude Code / Claude Desktop configs.")
                return
            for r in rows:
                secrets = f" · {len(r['secrets_in_file'])} secret(s) in the file" if r["secrets_in_file"] else ""
                print(f"{r['name']:<18} {r['from']:<15} {r['transport']:<5} {r['status']:<12} {r['note']}{secrets}")
            if not a.yes:
                print("\nNothing saved. Re-run with --yes to add them" + (" (and --move-secrets to put file secrets into .env)" if any(
                    r["secrets_in_file"] for r in rows) else "") + ".")
                return
            added = apply(s, names=[a.name] if a.name else None, move_secrets=a.move_secrets)
            print(f"added: {', '.join(added) or 'nothing new'}" + ("  ·  test them with `kbos connect test <name>`" if added else ""))
    except (KeyError, ValueError, ConnectorError) as exc:
        sys.exit(str(exc).strip("'\""))


def cmd_notebook(a):
    from ...connectors import notebooklm
    from ...connectors.client import ConnectorError
    svc = _svc()
    try:
        if a.action == "list":
            for nb in asyncio.run(notebooklm.notebooks(svc.settings)):
                print(f"{nb.get('id', '')}  {nb.get('source_count', 0):>3} sources  {nb.get('title', '')}")
        elif a.action == "ask":
            if len(a.words) < 2:
                sys.exit('kbos notebook ask "<notebook>" <question>')
            r = asyncio.run(notebooklm.ask(svc.settings, a.words[0], " ".join(a.words[1:])))
            print(f"[{r['notebook']}]\n{r['answer']}")
        else:
            if len(a.words) != 2:
                sys.exit(f'kbos notebook studio "<notebook>" <{"|".join(notebooklm.STUDIO_TYPES)}>')
            print(f"making a {a.words[1]} in NotebookLM (this can take several minutes)…", flush=True)
            r = asyncio.run(notebooklm.studio(svc, a.words[0], a.words[1], a.prompt))
            print(f"saved {r['file']}" + (f"\nvault page: {r['page']}" if r["page"] else ""))
    except KeyError:
        sys.exit("NotebookLM isn't connected yet: kbos connect notebooklm")
    except ConnectorError as exc:
        sys.exit(str(exc))


def cmd_computer(a):
    from ... import computer
    svc = _svc()
    if a.action == "access":
        if a.level not in ("read", "commands", "full"):
            sys.exit("kbos computer access read|commands|full")
        _set_setting("computer", "access", a.level)
        print(f"computer access: {a.level}" + {"read": " (learn only)", "commands": " (safe commands run; anything else asks you)",
                                                 "full": " (commands + desktop-control connectors; every action asks you)"}[a.level])
    elif a.action == "scan":
        p = computer.scan(svc)
        print(f"Saved '{p['document']}': {len(p['drives'])} drives · {len(p['projects'])} projects · {len(p['git_repos'])} git repos · "
              f"{len(p['apps'])} apps · {len(p['dev_tools'])} dev tools")
    elif a.action == "suggest":
        rows = computer.suggest(svc)
        if not rows:
            print("Nothing new to suggest: your folders are already synced.")
        for r in rows:
            print(f"  {r['path']:<50} {r['files']:,}{'+' if r['more'] else ''} files")
        if rows:
            print('\nAdd the ones you want to factory/config/settings.toml:\n  [[knowledge.sync]]\n  path = "<folder>"\nthen `kbos sync`.')
    else:  # show
        print(computer.render(computer.profile(svc)))


def _set_setting(section: str, key: str, value: str, path=None) -> None:
    """Set one `key = "value"` in a [section] of the personal settings.toml (added if missing)."""
    import re as _re
    from ...config import settings_file
    f = path or settings_file()
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    head = _re.search(rf"^\[{section}\]\s*$", text, _re.M)
    line = f'{key} = "{value}"'
    if not head:
        text = text.rstrip() + f"\n\n[{section}]\n{line}\n"
    else:
        start = head.end()
        nxt = _re.search(r"^\[", text[start:], _re.M)
        end = start + nxt.start() if nxt else len(text)
        body = text[start:end]
        if _re.search(rf"^{key}\s*=.*$", body, _re.M):
            body = _re.sub(rf"^{key}\s*=.*$", line, body, count=1, flags=_re.M)
        else:
            body = "\n" + line + body
        text = text[:start] + body + text[end:]
    from ...storage.atomic import atomic_write_text
    atomic_write_text(f, text)


def _minutes(text: str) -> int:
    """"30m", "2h", "1d" or plain minutes."""
    t = (text or "60").strip().lower()
    mult = {"m": 1, "h": 60, "d": 1440}.get(t[-1:], None)
    return int(float(t[:-1]) * mult) if mult else int(t)
