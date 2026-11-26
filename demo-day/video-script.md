# The 5-minute Demo Day video

Session 9 asks for four things, in any order, in up to 5 minutes: the problem, how you and your build solve it, the
build running with evidence it works, and the numbers or the ask. About 700 spoken words at 140 a minute. The founder
speaks on camera for the hook, the receiver and the ask; the build is shown running in real screen recordings on
stand-in data (`python ops/scripts/demo_trust.py --serve`); a short animated clip covers the concept. `[Brackets]` are
filled from the first receiver session (see [receiver and evidence](receiver-and-evidence.md)).

| Time | On screen | Say |
|---|---|---|
| **0:00–0:20 · Hook** | founder on camera | "At the plant, when a line stopped, the fix often lived in one person's head. If he was off shift, finding it again could cost hours. Every business has this: what the company knows lives in people's heads and chats, and it walks out the door." |
| **0:20–0:45 · Who has to say yes** | founder on camera | "`[The owner]` runs five companies. There's no single place where the answers live. Today, '`[their question]`' takes `[N minutes]`. My next yes is `[the owner]`. To say yes, they need to see their own questions answered from their own documents, with the source, without me in the room." |
| **0:45–1:25 · How I solve it** | animated concept clip, then [`flow.svg`](flow.svg) | "So I built KBOS. I turn scattered documents, notes and chats into one trusted memory, so the tools a team already uses answer with the source. Files come in. A gate decides what is allowed to become true. Everything is kept with its source and date, and each company gets its own workspace, so they never mix. Two things always stay human: what becomes true, and anything that gets sent." |
| **1:25–3:05 · The build running** | screen: cited answer and its passage; "I don't know"; the same answer in a second tool; the Porto proposal waiting in `kbos memory review`; the refused planted instruction; `kbos recall --as-of` | "This is the real build, on made-up data. It answers in seconds, with the source. It says it doesn't know instead of guessing. A second tool reads the same memory. Another tool's claim waits in review, and I reject it. A planted instruction never gets in. And when a fact changes, the old one is kept as history." |
| **3:05–3:55 · Evidence** | the receiver table; the benchmark table | "With `[the owner]`, '`[question]`' went from `[N minutes]` to `[M seconds]`, with the source, and `[they]` ran one without me: '`[quote]`'. On held-out benchmark cases, KBOS scores 81% where a keep-everything memory scores 39%, and it kept out all 8 planted instructions. The weak spot is stale facts, 3 of 8, and it's shown on purpose." |
| **3:55–4:40 · The ask** | founder on camera | "`[The owner]`: a free two-week pilot on `[one company]`, from `[date]`. We time your slowest question before and after. If it saves what it costs you today, we talk about the other four. Your yes by `[date]`. If you run several companies, the repo and a try-it guide are linked below." |
| **4:40–5:00 · Close** | founder on camera | "I started this course with a defect flow for one shift. It became one trusted memory for any business. It's not about storing more. It's about what you can trust. I'm `[your name]`, and this is KBOS." |

**Before recording:** keep the browser and terminal free of real folders, paths and notifications; stop at 5:00.
