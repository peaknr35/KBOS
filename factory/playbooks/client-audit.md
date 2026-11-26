# Playbook: client discovery audit (before KBOS is set up for a client)

KBOS is only as personal as what you learn about the client before setup. This audit is that learning, done once
in depth and repeated at 30 and 90 days. Run it as a call or a site visit, with their files open.

**The one rule: every question must change something.** Each answer lands in one of these places:
- a setting;
- a memory or standing answer;
- a vocabulary term;
- an access rule;
- a test in their proof folder;
- a feature turned **off**.

A question whose answer changes nothing is paperwork; drop it. The "Lands in" column below is the test.

Propose before you move: nothing is installed, imported or switched on until the client has read the audit summary
(step 4) and said yes. Use their words, not yours. Client data never goes into this repo, a chat or a ticket: the
answers live on the client's machine in `data/setup/` and `data/next-yes/`.

## 1. Before the call (15 minutes)
1. Ask for: one folder they look things up in, one week of the questions people ask (an email thread, a chat
   export, a notebook photo), and their price sheet or policy document.
2. Read them first. Write down the 10 questions you think they get most, and the words they use for their own
   products, jobs and customers. On the call, you confirm instead of asking from scratch.

## 2. The audit: eight parts, asked in this order
Ask one question at a time. Write the answer in their words. If they don't know, write "unknown" and move on;
an honest unknown beats a guess.

| # | Part | Ask | Lands in |
|---|---|---|---|
| 1 | **Outcome** | In 90 days, what would make you say "this was worth it"? What number would change: time to answer, calls to the owner, mistakes, hours a week? | the pass score and the baseline in `data/next-yes/` (setup steps `baseline`, `questions`) |
| 2 | **Repeat questions** | What do people ask over and over? Who asks (staff, customers, you)? Where does the right answer live today, and who is the only person who knows it? | setup `questions` (5–20, with `-> right answer`); `kbos standing add "<question>" --scope client:<name>` for the ones that must always be answered the same way |
| 3 | **Sources** | Which folders, drives, Notion pages or inboxes hold the answers? Which are out of date or wrong, and must never be used? | setup `folder` and `[[knowledge.sync]]`; the wrong ones are left out, never imported "just in case" |
| 4 | **Their words** | What do you call your products, services, jobs and customer types? Which names do people mix up? Any words you never want used? | `kbos vocab add "<official name>" --alt "<what people say>" --scope client:<name>`, or `kbos vocab import <glossary>`; setup `topics` |
| 5 | **People and access** | Who will use it? Who may see prices, payroll, client files? Who must never see what? Who approves what the AI writes? | `kbos people add <name>` and its board token; `kbos grant` for anything time-limited; the approver noted as a memory |
| 6 | **Rules and risk** | Is any of this client or personal data? Any rule you work under (tax, health, legal, insurance)? Can anything leave this computer? Most you'd spend on AI per day? | setup `sensitive`, `cloud`, `daily_usd`; a regulated firm starts from `factory/config/client-profile.toml` (local only); `[budget] hard_daily_usd` |
| 7 | **Voice and limits** | How should answers sound? What should it never recommend or promise (competitors, prices it can't confirm, advice it's not allowed to give)? When should it say "ask a person"? | setup `assistant_name`, `voice`, `never_recommend`; a pinned preference: `kbos remember "<rule>" --kind preference --pin --scope client:<name>` |
| 8 | **What they don't need** | Of everything KBOS does (research crew, wiki, board, voice, Telegram, WhatsApp, calendar, web search), what would they never use, or not trust yet? | turned **off** in `settings.toml` (or left off). Less to learn, less to secure, less to break |

Facts about the business that came up along the way ("we close on Sundays", "the senior tech handles boilers") go in as
`kbos remember "<fact>" --kind fact --scope client:<name>`. Read each one back before saving it.

## 3. Write it down
- `data/setup/answers.yaml` uses the setup interview's keys: `org`, `business`, `assistant_name`, `voice`, `folder`,
  `questions`, `baseline`, `sensitive`, `cloud`, `daily_usd`, `local_model`, `topics`, `never_recommend`.
- Everything else (people, vocabulary, standing questions, facts, features turned off) goes in a short audit summary:
  `data/next-yes/audit-<date>.md`. It has one line per decision, each with the answer it came from.
- Mark each line with how you know it: **they said it**, **you saw it in a file**, or **unknown**.

## 4. Read back, then set up
1. Read the summary back to the client. Cover: the outcome, the top 10 questions, what stays on the machine, who sees
   what, and what's turned off. Fix anything they correct. Get a plain yes.
2. Run `kbos install --answers data/setup/answers.yaml`. It shows every settings change before writing it.
3. Add the vocabulary, standing questions, people and facts from the summary, using the commands in the table.
4. Run the acceptance check from their own questions (the proof folder). Record the score and the time per answer
   next to the baseline from part 1. That score is the claim; nothing else is.

## 5. Again at 30 and 90 days
Ask three things:
- What did it get wrong?
- What did you stop using?
- What do people ask now that they didn't before?

Then:
- turn the answers into new standing questions, vocabulary or features turned off;
- re-run the acceptance check;
- compare it with the first score.

The audit is never "done"; each round makes the setup fit them better.

## Done when
- The answers file and the audit summary exist, and the client said yes to the summary.
- Every line of the summary landed somewhere: a setting, a memory, a term, an access rule, a test, or a feature off.
- The acceptance score and the baseline are recorded side by side.
- Nothing the client keeps private left their machine.
