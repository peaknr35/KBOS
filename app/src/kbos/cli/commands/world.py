"""`kbos` commands for the people in your work (M73 part 2): contacts (people, organisations, proposals) and owed
(what you owe and what you're owed; `--all` is the owner's roll-up across company workspaces)."""

from __future__ import annotations

import sys


def _svc():
    """The services, looked up in main at call time (tests replace `kbos.cli.main._svc`)."""
    from .. import main
    return main._svc()


def _world():
    from ...world import World
    return World(_svc().db.conn)


def _person_line(p: dict) -> str:
    extra = [x for x in (p.get("org"), p.get("role")) if x]
    names = f"  aka {', '.join(p['aliases'])}" if p.get("aliases") else ""
    return f"{p['id']}  {p['name']}" + (f" ({', '.join(extra)})" if extra else "") + names


def cmd_contacts(a):
    """kbos contacts list | add <name> | show <name> | log <name> "<what happened>" | alias <name> --alias X | merge <keep> <merge> |
    review | accept <id> | reject <id>"""
    from ...world import Ambiguous, NotFound
    from ...world.store import CHANGE_PERSON, NEW_PERSON, SAME_PERSON
    w = _world()
    words = a.words or []
    try:
        if a.action == "list":
            people = w.people()
            print("\n".join(_person_line(p) for p in people) if people else "no contacts yet: kbos contacts add \"<name>\"")
        elif a.action == "add":
            if not words:
                sys.exit('kbos contacts add "<name>" [--org X] [--alias Y] [--email Z] [--role R]')
            same = w.resolve(words[0])
            r = w.write(NEW_PERSON, {"name": words[0], "org": a.org, "role": a.role or "", "aliases": a.alias or [],
                                     "emails": a.email or []})
            print(f"added {r.id}" + (f" (also called {words[0]}: {', '.join(p['id'] for p in same)}; "
                                      f"same person? kbos contacts merge <keep> <other>)" if same else ""))
        elif a.action == "show":
            p = w.one(" ".join(words))
            print(_person_line(p))
            for i in p["identifiers"]:
                print(f"  {i['kind']}: {i['value']}")
            last = w.last_contact(p["id"])
            if last:
                print(f"  last contact: {last['at'][:10]} ({last['kind']}) {last['summary']}".rstrip())
            for act in w.actions(person_id=p["id"]):
                print("  " + _action_line(act))
        elif a.action == "log":
            if len(words) < 2:
                sys.exit('kbos contacts log "<name>" "<what happened>" [--kind call|met|email|message|note] [--on YYYY-MM-DD]')
            kw = {"kind": a.kind} if a.kind else {}
            w.log(words[0], " ".join(words[1:]), when=a.on, **kw)
            print(f"logged contact with {w.one(words[0])['name']}")
        elif a.action == "alias":
            if not words or not a.alias:
                sys.exit('kbos contacts alias "<name>" --alias "<other name>"')
            print(f"updated {w.write(CHANGE_PERSON, {'person': words[0], 'aliases': a.alias}).id}")
        elif a.action == "merge":
            if len(words) != 2:
                sys.exit("kbos contacts merge <keep> <merge>: two names or ids")
            print(f"merged into {w.write(SAME_PERSON, {'keep': words[0], 'merge': words[1]}).id}")
        elif a.action == "review":
            props = w.proposals()
            if not props:
                print("nothing waiting: every person and action came from you or was approved")
            for p in props:
                print(f"{p['id']}  {p['kind']} from {p['source']}: {p['payload']}" + (f"  ({p['why']})" if p["why"] else ""))
            if props:
                print("kbos contacts accept <id>  ·  kbos contacts reject <id>")
        elif a.action in ("accept", "reject"):
            if not words:
                sys.exit(f"kbos contacts {a.action} <proposal id>")
            if a.action == "accept":
                print(f"accepted: {w.accept(words[0])}")
            else:
                w.reject(words[0])
                print("rejected: nothing was written")
    except (Ambiguous, NotFound, ValueError) as exc:
        sys.exit(str(exc))


def _action_line(act: dict) -> str:
    from ...world.store import ME
    who = act.get("person") or act.get("org") or "someone"
    way = f"you owe {who}" if act["direction"] == ME else f"{who} owes you"
    return f"{act['id']}  {way}: {act['title']}" + (f"  (due {act['due_on']})" if act.get("due_on") else "")


def cmd_owed(a):
    """kbos owed [list] [--to NAME] [--them] | add "<what>" --to NAME [--them] [--due DATE] | done <id> | drop <id> | --all"""
    from ...world import Ambiguous, NotFound
    from ...world import vocab as V
    from ...world.store import NEW_ACTION, THEM, ME
    if a.all:
        return _owed_all()
    w = _world()
    try:
        if a.action == "add":
            if not a.words or not a.to:
                sys.exit('kbos owed add "<what>" --to "<name>" [--them] [--due YYYY-MM-DD]')
            r = w.write(NEW_ACTION, {"title": " ".join(a.words), "person": a.to, "direction": THEM if a.them else ME,
                                     "due_on": a.due})
            print(f"added {r.id}")
        elif a.action in ("done", "drop"):
            if not a.words:
                sys.exit(f"kbos owed {a.action} <action id>")
            w.close(a.words[0], V.DONE if a.action == "done" else V.DROPPED)
            print(f"{a.action}: {a.words[0]}")
        else:
            synced = w.sync_commitments()
            person = w.one(a.to)["id"] if a.to else None
            acts = w.actions(person_id=person, direction=(THEM if a.them else None))
            if synced["added"]:
                print(f"({synced['added']} promise(s) from your memory added)")
            print("\n".join(_action_line(x) for x in acts) if acts else "nothing open")
    except (Ambiguous, NotFound, ValueError) as exc:
        sys.exit(str(exc))


def _owed_all():
    from ...world import rollup
    folders = rollup.roots()
    if not folders:
        sys.exit("no workspaces to look in: set [world] workspaces (or [guard] isolate) in settings.toml")
    rows = rollup.owed_all(folders)
    if not rows:
        print("no company workspaces found in: " + ", ".join(map(str, folders)))
    for r in rows:
        print(f"\n{r['workspace']}")
        if "error" in r:
            print(f"  {r['error']}")
            continue
        if not r["actions"]:
            print("  nothing open")
        for act in r["actions"]:
            print(f"  {_action_line({**act, 'id': ''}).strip()}")
    print("\nRead from each workspace's own database; nothing was copied between them.")


def cmd_who(a):
    """kbos who "<name>": one person's dossier (M73 part 3). Reads only."""
    import json
    from ...world import Ambiguous, NotFound
    from ...world.dossier import dossier, render
    try:
        d = dossier(_world(), " ".join(a.name))
    except (Ambiguous, NotFound) as exc:
        sys.exit(str(exc))
    print(json.dumps(d, indent=2, ensure_ascii=False) if a.json else render(d))


def cmd_workspace(a):
    """kbos workspace list | add <name> <folder> [--no-git] | remove <name> (M73 part 7)."""
    from pathlib import Path
    from ...world import workspaces as W
    path = _svc().settings.workspaces_file
    try:
        if a.action == "list":
            data = W.load(path)
            print("\n".join(f"{n}  {w['folder']}" for n, w in sorted(data.items())) if data
                  else "no workspaces yet: kbos workspace add <name> <folder>")
        elif a.action == "add":
            if len(a.words) != 2:
                sys.exit("kbos workspace add <name> <folder> [--no-git]")
            d = W.add(path, a.words[0], Path(a.words[1]), git=not a.no_git)
            print(f"registered {d['registered']}" + ("; ran git init" if d["git_init"] else "")
                  + f"; secret scan before each commit: {d['hook']}.  Enter it: kbos work-on {d['registered']}")
        elif a.action == "remove":
            if not a.words:
                sys.exit("kbos workspace remove <name>")
            print(f"forgot {a.words[0]} (the folder is untouched)" if W.remove(path, a.words[0]) else f"no workspace {a.words[0]}")
    except (KeyError, ValueError) as exc:
        sys.exit(str(exc).strip("'\""))


def cmd_work_on(a):
    """kbos work-on <name>: where the workspace is, its git state, and what's open there (M73 part 7)."""
    import subprocess
    from pathlib import Path
    from ...world import workspaces as W
    svc = _svc()
    try:
        ws = W.get(svc.settings.workspaces_file, a.name)
    except KeyError as exc:
        sys.exit(str(exc).strip("'\""))
    folder = Path(ws["folder"])
    if not folder.is_dir():
        sys.exit(f"{folder} is gone. kbos workspace remove {a.name}, or add it again where it lives now")
    print(f"{a.name}: {folder}")
    if (folder / ".git").exists():
        st = subprocess.run(["git", "-c", "safe.directory=*", "status", "--short", "--branch"], cwd=folder,
                            capture_output=True, text=True).stdout.splitlines()
        if st:
            print(f"  git: {st[0].lstrip('# ')}, {len(st) - 1} changed file(s)")
    rows = svc.db.conn.execute(
        "SELECT kind, content FROM memories WHERE status='active' AND kind IN ('thread','commitment') AND scope=? "
        "ORDER BY updated_at DESC LIMIT 8", (f"project:{a.name}",)).fetchall()
    for r in rows:
        print(f"  open {r['kind']}: {r['content']}")
    print(f'  cd "{folder}"')


def cmd_inbox(a):
    """kbos inbox [list | process] (M73 part 4): sessions saved at their end, and turning them into proposals now."""
    from ...inbox import process as P
    svc = _svc()
    folder = svc.settings.inbox_sessions_dir
    if a.action == "process":
        done = P.process(svc, folder)
        for r in done:
            print(P.render(r))
        print(f"{len(done)} saved session(s) processed" + (". Review: kbos memory review" if done else ""))
        return
    n = P.waiting(folder)
    print(f"{n} saved session(s) waiting in {folder}" + (": kbos inbox process (or the next idle sleep)" if n else ""))


def cmd_summary(a):
    """kbos summary [show | rewrite | fade] (M73 part 5)."""
    from ...memory.reports import owner_summary as O
    svc = _svc()
    path = svc.settings.summary_dir / "owner-summary.md"
    if a.action == "rewrite":
        r = O.rewrite(svc)
        if r.get("held"):
            print(f"held: you edited the summary, so today's version is in {r['held']} for you to merge")
            return
        print(f"rewrote {r['written']}" + (f"; {len(r['retired'])} line(s) retired to today's log" if r["retired"] else "")
              + (f"; snapshot {r['snapshot']}" if r["snapshot"] else ""))
        return
    if a.action == "fade":
        from ...storage import tx
        with tx(svc.db.conn):
            n = O.fade_counters(svc.db.conn)
        print(f"halved the helped/hurt counters of {n} memories not recalled in 30 days")
        return
    print(path.read_text(encoding="utf-8") if path.is_file() else "no summary yet: kbos summary rewrite")


def cmd_meeting(a):
    """kbos meeting import <file> [--title] [--on] [--me] (M73 part 6): proposals only."""
    from pathlib import Path
    from ...world.transcripts import propose
    try:
        r = propose(_world(), Path(a.file), title=a.title or "", held_on=a.on or "", me=a.me)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
    print(f"read {r['lines']} spoken line(s); proposed the meeting with {', '.join(r['people']) or 'no one else'} "
          f"and {len(r['actions'])} action(s). Review: kbos memory review")
    if not a.me:
        print('  tip: --me "<your name>" turns your own promises into what you owe')


def cmd_email(a):
    """kbos email triage [--days N] [--propose] | label <sender|@domain> <label> | draft <id> --say "..." (M73 part 6)."""
    from ...world import email as E
    svc = _svc()
    s = svc.settings
    try:
        if a.action == "label":
            if len(a.words) != 2:
                sys.exit("kbos email label <sender@x.com | @x.com> important|later|ignore")
            E.learn(s.email_rules_file, a.words[0], a.words[1])
            print(f"from now on, {a.words[0]} is {a.words[1]}")
        elif a.action == "draft":
            if not a.words or not a.say:
                sys.exit('kbos email draft <email id> --say "what you want to say"')
            path = E.draft(svc.db.conn, s.drafts_dir, a.words[0], a.say)
            print(f"draft written to {path}. KBOS never sends: copy it into your mail app and send it yourself.")
        else:
            sorted_mail = E.triage(svc.db.conn, s.email_rules_file, days=a.days)
            for label, items in sorted_mail.items():
                if not items:
                    continue
                print(f"\n{label} ({len(items)})")
                for m in items[:25]:
                    print(f"  {m['id']}  {m['sender']}{' [contact]' if m['contact'] else ''}: {m['subject'][:80]}")
            if not any(sorted_mail.values()):
                print(f"no synced email in the last {a.days} days (kbos connect sync gmail)")
            if a.propose:
                props = E.propose_senders(_world(), sorted_mail)
                print(f"\nproposed {len(props)} sender(s) as contacts. Review: kbos memory review")
            elif sorted_mail.get("new"):
                print("\nTeach it: kbos email label <sender or @domain> important|later|ignore")
    except ValueError as exc:
        sys.exit(str(exc))
