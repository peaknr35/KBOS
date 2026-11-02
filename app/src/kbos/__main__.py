import sys

if sys.argv[1:2] == ["context"]:              # the session-start brief: a fast path past the full CLI (M66)
    from kbos.session_brief import main as _brief
    sys.exit(_brief(sys.argv[2:]))
if sys.argv[1:2] == ["observe"]:              # the per-prompt observer hook: the same fast path (M67)
    from kbos.observer.hook import main as _observe
    sys.exit(_observe(sys.argv[2:]))

from kbos.cli.main import main  # noqa: E402

main()
