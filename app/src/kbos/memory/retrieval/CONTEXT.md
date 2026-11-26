# memory/retrieval/ — recall

One job: `recall.py` builds the recall packet for a request: pinned + the newest preferences + keyword / semantic
matches + synapse-linked memories, within the token budget and the request's scope (`global` + its scope only).
A current memory that names the value it replaced is handed over with that value masked (`without_replaced`), unless
the question asks about the past (`asks_about_past`) or names that value; the stored words never change. Only a mention
tied to the change is masked (after left / no longer / not / from / sold …, same clause, not somebody else's clause).
Each item carries the handed wording as `item["said"]` (`content` stays as stored): code that prints items should use it.
Links between memories change only after an outcome is known (`loop/reconsolidate.py`): co-retrieval alone teaches nothing.


## Work here (the contract)
- **Load:** this file, then `recall.py` (the recall packet: pinned, newest preferences, matches, linked memories).
- **Skip:** `../loop/` (it changes link weights; recall only reads them); `../semantic/` writes.
- **Process:**
    1. Reproduce with a small memory set in `test_memory.py`.
    2. Recall stays inside the token budget and the request's scope (`global` plus one).
    3. It abstains below the relevance floor: nothing is better than a wrong memory. Run Verify.
- **Outputs:** code plus a test.
- **Human check:** The owner opens the "why" panel on one answer: it lists the memories used, and none from another client's scope.
- **System role:** The outflow valve from memory into every answer. `helped` / `hurt` and freshness reach ranking only when `recency_decay` is on (off by default), so the feedback loop from answers to ranking is wired but open (M72).
