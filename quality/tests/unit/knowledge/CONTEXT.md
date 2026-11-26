# quality/tests/unit/knowledge/ — tests for documents, search, answers, the wiki, vocabulary, graphs and context packing

| File | Covers (`app/src/kbos/…`) |
|---|---|
| `test_knowledge.py` | `knowledge/`: ingest, collections, project labels, secret masking, evidence budget |
| `test_parallel_import.py` | big imports parse in worker processes with results identical to serial |
| `test_search_scale.py` | big-library search reads covering indexes, never passage rows, with results identical to the plain join |
| `test_knowledge_screen.py` | the Knowledge screen's newest-documents list: identical to the old query, reads the ingested_at index |
| `test_router_cache.py` | easy → cheap model (reason in ledger), hard stays big; cache hit, miss after ingest, none for abstained/follow-ups/TTL 0 |
| `test_vocab.py` | the business vocabulary (M31): synonyms resolve, one label one meaning, scopes never leak, relations checked against the schema, import tags + proposes with why, approval re-tags, frontmatter links, synonym search, the model sees only the retrieved glossary, the graph, wiki official names |
| `test_evidence_compose.py` | evidence composition (M32): complementary passages beat repeats, missing terms (filler ignored), a wiki page that only repeats its source is dropped, one that adds something is labelled the same source |
| `test_contextlab.py` | Context Lab (M34): each strategy sends exactly what it says, the answer key never reaches a request, an invented quote fails, over budget is infeasible (never cut), the summary only from omitted documents, injection caught, the ICM folder the only difference, the report's best, the packet searches a sandbox |
| `test_graphify.py` | `graphify/`: typed edges + provenance on a mixed fixture, skips, cache, explain/path/ask, `--infer`, MCP tools |
| `test_wiki.py` | `wiki/`: compile, lint, log |
| `test_prompt_cache.py` | M50: the stable prefix leads and is cached for Anthropic, cached tokens read for both wire formats, cost with and without cached rates |
| `test_answer_honesty.py` | (see the file's docstring) |
| `test_context_pack.py` | (see the file's docstring) |
| `test_ingest_guards.py` | (see the file's docstring) |
| `test_intent.py` | (see the file's docstring) |
| `test_knowledge_dates.py` | (see the file's docstring) |
| `test_reasoning_gate.py` | (see the file's docstring) |
| `test_vault_layout.py` | (see the file's docstring) |
| `test_vector_cache.py` | (see the file's docstring) |
| `test_ask_path.py` | one `evidence()` call embeds the question once with the same passages as embedding per collection; top-k equals a full stable sort |

## Work here (the contract)
- **Load:** this file, then the one test file for the code you change (the table says which).
- **Skip:** the other test groups (`../`); other files here unless the table points to them.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run this folder (`.venv/Scripts/python -m pytest -q quality/tests/unit/knowledge`), then the whole suite before finishing.
- **Outputs:** a test file here, and its row in the table above.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.
- **System role:** part of the balancing loop on code quality (`../../CONTEXT.md`). It only runs when someone runs it.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/knowledge`
