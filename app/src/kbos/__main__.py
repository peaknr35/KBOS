import sys

if sys.argv[1:2] == ["context"]:              # the session-start brief: a fast path past the full CLI (M66)
    from kbos.session_brief import main as _brief
    sys.exit(_brief(sys.argv[2:]))
if sys.argv[1:2] == ["observe"]:              # the per-prompt observer hook: the same fast path (M67)
    from kbos.observer.hook import main as _observe
    sys.exit(_observe(sys.argv[2:]))

if sys.argv[1:2] == ["receipt"]:              # the per-answer receipt hook (Stop): the same fast path (M68)
    from kbos.capsules.receipt import main as _receipt
    sys.exit(_receipt(sys.argv[2:]))

if sys.argv[1:2] == ["inbox-save"]:                 # M73 part 4: the session-end hook saves only, so it starts fast
    from kbos.inbox.save import main as _save
    sys.exit(_save(sys.argv[2:]))
if sys.argv[1:2] == ["guard"]:                # the PreToolUse guard (M73 part 1): the same fast path
    from kbos.guard.hook import main as _guard
    sys.exit(_guard(sys.argv[2:]))

from kbos.cli.main import main  # noqa: E402

main()
