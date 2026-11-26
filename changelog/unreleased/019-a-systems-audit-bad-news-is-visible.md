## Unreleased — A systems audit: bad news is visible, and an AI can't correct your facts

- **An AI tool's "correction" no longer replaces your fact.** Over MCP, `feedback(correction=…)` was stored as your own
  correction, so any connected AI could overwrite something you set. Now it waits for your yes, and the history says
  which tool tried ("Cursor's correction of an answer"). The same goes for a script on the REST API. Your own
  corrections (the dashboard, `kbos feedback`, voice) still replace the old fact right away.
- **Your trust level is written down.** It was unset, which KBOS read as "auto", the highest level. Your settings now
  say `trust_level = "review"`, and `kbos doctor` warns whenever it's unset.
- **Today shows how long things have waited.** "Needs your review" now says how many memories are waiting and how old
  the oldest one is, oldest first. It used to show the 10 newest, so old items stayed hidden.
- **Doctor reads the nightly sync's real result.** A sync task that failed every night used to read as healthy; doctor
  now shows the last result and the error code.
- **A broken spend count pauses paid work instead of switching the caps off**, and it's logged. Chat keeps working on
  your local model.
- **Cleanup runs once a day on its own.** Your retention policy (`factory/config/policies/retention.yaml`) used to apply
  only when someone typed `kbos maintenance`.
- **Evals no longer depend on your settings.** The eval sandbox pins its own trust level, so changing yours can't make a
  case pass or fail.
- **Every busy folder says how to work in it.** Twelve folder guides gained a short contract: what to load, what to skip,
  the steps, what it produces, who checks it, and which stock and feedback loop it belongs to. `check_icm.py` counts how
  many code folders have one (10 of 65 so far), and the folder template includes it.
- **Business work moved to its own workspace** (`E:\kbos-business`): the founder pack, the Shark Tank Proof pack, the
  course and 11 loose plan notes, with client stages (discover, offer, pitch, pilot). The KBOS repo now holds the
  product only. The old root `config/settings.toml`, which KBOS didn't read, is in `_archive/`.

