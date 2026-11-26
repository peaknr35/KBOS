# next-yes/ — what you can honestly say about your work

One folder for your proof. Pitches, offers and proposals are built from it, and never replace it.
Your assistant follows `factory/playbooks/next-yes.md` (ask it: "make a pitch for <who> from my next-yes folder").

**One sentence:** For <who>, I <do what> so they can <result>.
**Next yes I'm after:** <a customer / a funder / my boss / the people who'll use it>, agreeing to <what>.

| Path | Holds | Change it when |
|---|---|---|
| `me.md` | Who you are, what you do, your one- and three-sentence versions | Your story changes |
| `work/` | One file per project, client or pilot, with its claims (copy `work/TEMPLATE.md`) | You do more or get new proof |
| `evidence/` | The originals: screenshots, emails, exports, recordings. `evidence/evidence-log.md` lists them | You get new proof |
| `people/` | `people/people.md`: who you worked with, what they said, whether you may name them | You work with someone new |
| `opportunities/` | One file per customer, funder or internal ask (copy `opportunities/TEMPLATE.md`) | You find or chase something |
| `outputs/` | Every pitch you make, named `<YYYY-MM-DD>-<who>.md` | Every time you pitch |

## Every claim carries two labels
- **How you know it:** `MEASURED` (counted, timed, signed) · `SAID` (someone wrote or recorded it) · `PLANNED`
  (an estimate or goal; never added up into results).
- **Who may see it:** `PUBLIC` · `NO NAMES` (no names, logos or details that identify anyone) · `ASK FIRST`
  (needs their permission) · `PRIVATE` (never leaves this folder).

## Rules
- One home per number: it lives in its `work/` file with its evidence id. Pitches copy it; fix it there and rebuild.
- Originals stay untouched in `evidence/`. Summaries go in `work/`.
- Date every claim. Write down what broke and what you changed: that's proof too.
- This folder is private (it sits in `data/`). Nothing labeled `PRIVATE` goes into `outputs/`.

## Work here (the contract)
- **Load:** this file, then the one template you will copy. If the task is in a subfolder (`evidence/`, `opportunities/`, `people/`, `work/`), read that folder's guide next and stop reading here.
- **Skip:** `../blueprint/`, `../spec/`, `../troubleshooting/`, `../vault/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the template to where the new thing lives; never fill a template in place.
    2. Changing a template changes every future copy: check one existing copy still makes sense.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** a copy somewhere else (or one improved template).
- **Human check:** The owner opens one fresh copy: every placeholder is obvious, and nothing personal is in the template.
