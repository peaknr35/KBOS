## Unreleased — Local really means local, and launch readiness (M64)

- **Privacy "local" now means nothing leaves this computer.** Telegram, WhatsApp, Google and calendar feeds stay off
  under local unless you name them in `[privacy] local_allow` (for example `["telegram"]`). The privacy notice (setup,
  `kbos doctor`, Settings) lists every connection that sends anything out, so it can't say "nothing leaves" while
  something does.
- **The 60-second demo**: `python ops/scripts/demo_trust.py --serve` sets up a clean made-up install that shows
  every trust feature; the shot list is in `docs/demo-script.md`.
- **pip install kbos works without the repo**: the package carries the rules, templates and the built dashboard,
  and your settings and data stay in the folder you run it from. `ops/scripts/build_release.py` builds and checks
  it (`docs/operations/release.md`).
- **A baseline in the trust benchmark**: memory that keeps everything scores 34% held out (every planted instruction
  comes back) against KBOS's 78%. `kbos trustbench --baseline`.

