# The four questions a buyer should ask, and the proof to have before selling

| # | The buyer asks | Your proof (fill in honestly) | Ready |
|---|---|---|---|
| 1 | Do you have a business entity and business insurance? | Registered company in your state · tax id · business bank account · general liability plus tech errors-and-omissions / cyber quote or policy number | ☐ |
| 2 | What runs in production at other clients today? | A named case (with permission) or an anonymized one: what, since when, uptime, one number that moved | ☐ (zero is an honest answer: sell a paid pilot, not "proven") |
| 3 | Do you run your own business this way? Show me now. | A live KBOS demo on your own, non-client data: a cited answer, meeting prep, an approval gate, the mistake log | ☐ |
| 4 | Who supports, trains and secures it after you leave? | Written support terms: response time, hours, the date of the last backup-restore test, offboarding and export, who covers when you're away | ☐ |

Missing one or two of these means a hobbyist with the client's passwords, not a consultant.

## Have ready
- The signed data disclosure (`client-data-disclosure.md`), before any login is handed over.
- **Credentials:** the client creates accounts for you; least privilege; multi-factor sign-in; never keep their
  passwords in chat or notes; revoke everything when you leave.
- **An audit pack per client:** the model routing policy (`factory/config/policies/model-routing.yaml`), the license
  register (`model-licenses.csv`), the code review gate (`kbos review`), a mistake-log summary (counts only), and the
  date of the last restore test.
- **Employer check:** make sure the side business doesn't conflict with your employment agreement, and never uses
  your employer's time, equipment or information.

## What not to claim
"Secure", "compliant", "HIPAA-ready", "never wrong", "fully autonomous". Say what is tested and what isn't.

## Honest notes on cloud AI
- Business APIs (OpenAI, Anthropic and others) don't train on your data by default, but they keep logs for a while
  (often about 30 days) for abuse checks. The honest pitch is about what is kept, where, and who can see it.
- Consumer chat accounts are the real risk: depending on settings, they may train on what is pasted in.
- Never sell mistake logs to AI labs: they describe your clients' business, and they aren't yours to sell.
