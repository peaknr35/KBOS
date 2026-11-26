## Unreleased — Next yes: pitch from your proof

- **A proof folder in every install.** `kbos install` now creates `data/next-yes/`: what you can honestly say about
  your work, each claim labeled by how you know it (measured, said by someone, planned) and who may see it (public,
  no names, ask first, private). An existing folder is never touched.
- **`kbos pitch "<who>"`** writes a pitch for one person (a customer, a funder, your boss, or the people who'll use
  it) from that folder: the one- and three-sentence versions, then the format that person needs. Private claims and
  the private part of `me.md` never reach the model. Any number or sales word ("proven", "secure") the folder can't
  back up is flagged at the top. `kbos pitch --check` lists what you can use and what's missing, with no model call.
  How to work with your assistant on it: `factory/playbooks/next-yes.md`.
- **Setup is an interview now.** A new `kbos install` asks about your business, the one folder of documents people
  look things up in, the questions they ask over and over, how long an answer takes today, and whether the data must
  stay on this computer, then sets KBOS up from your answers (assistant name and voice, privacy, model, spending cap,
  the folder). It shows every change before writing it, can be stopped and continued, and ends by running your own
  questions live: "6 of 7 answered from your documents with a source", saved as proof. Set up someone else from
  call notes with `kbos install --answers notes.yaml`; re-run your questions any time with `kbos acceptance --save`.

