# What leaves your building: data disclosure

Give this to a client **before** setup, and get it signed before any login is handed over.

Client: ____________  Date: ________  Prepared by: ____________ (business entity: ____________)

## 1. What we connect
| Source | Connected? | Scope (folders, labels, date range) | Read or write |
|---|---|---|---|
| Email | yes / no | | read only unless approved |
| Shared drive / documents | yes / no | | |
| Accounting / CRM | yes / no | | |

Default: we do **not** connect a whole inbox. We start with one approved folder or label for one workflow.

## 2. Where processing happens
| Data | Runs on | Leaves your building? | Used to train AI models? | Kept by the AI vendor? |
|---|---|---|---|---|
| Client files, contracts, pricing | A local model on hardware you control | No | No | No |
| Only if you opt in: non-sensitive text sent to a cloud API | Vendor: ______ | Yes | The vendor's business terms say no by default: copy the clause and the date here | The vendor's stated retention (often about 30 days of abuse and safety logs) |
| Passwords, bank records, HR, health data | Not processed | — | — | — |

Consumer AI apps (free or personal ChatGPT, Claude or Gemini accounts) are never used with your data.

In KBOS this is enforced, not promised: your projects or connectors are marked as client data
(`[privacy] client_projects`, `client_connectors`), and client data only ever reaches a local model unless you are
listed in `[privacy] cloud_ok_clients` after signing section 2.

## 3. Who can see it
- Your staff: __________
- Us, for support: __________ (access method, multi-factor sign-in, every access logged)
- Every agent action that sends, deletes, pays or changes an outside system waits for a named person's approval.

## 4. Your rights
- Export everything (files, memory, logs) on request within __ business days, in open formats.
- When you cancel, we delete our copies and credentials within __ days and confirm it in writing.
- Mistake and audit logs about your business stay on your system and are **never sold or shared**.

Client signature: ____________  Provider signature: ____________
