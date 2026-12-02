# Prompt for Person 1: data and proof

Paste everything below into your AI coding assistant, opened in the root of this repo.

---

You are working in the TariffProof repo during a hackathon. We have about 3 hours. Read
`README.md`, `SECURITY.md`, `contract/schema.json`, `core/search.py`, `core/build_index.py` and
`core/eval.py` first.

**Product:** 6-digit HS customs codes for small sellers shipping into the EU, each backed by cited
precedent rulings. An open model (NVIDIA Nemotron on Nebius Token Factory) with retrieval over real
customs rulings. 20% of the judging is "measurable model advantage against a reasonable baseline".
I own that proof.

**My folders:** `core/` and `eval/`. Do not edit `agent/`, `api/`, `web/`, `contract/`, `shared/`.
I may add tests under `tests/` but never weaken existing ones. Interfaces other people depend on and
that must not change: `search_rulings(query, k)`, `get_ruling(id)`, `ruling_exists(id)`, `backend()`
in `core/search.py`, and the `results.json` shape documented in `core/eval.py`.

**Tasks, in this order:**

1. **Index (by minute 20).** Implement `load_records()` in `core/build_index.py`.
   Dataset: Hugging Face `Dayanand314Krishna/cross_rulings_hts_dataset_for_tariffs` (Apache-2.0,
   reported splits 18,254 train / 200 validation / 200 test, reported as one `messages` chat column:
   user question, assistant answer with HTS code and reasoning). Print two rows and confirm the real
   format before writing the parser. Index the TRAIN split only. Give each ruling a stable id.
   Extract the 10-digit HTS code from the answer. Then run `python -m core.build_index` and check
   that `core.search.backend()` returns `"sqlite"`.
2. **Leakage control.** Drop train rows that are near-duplicates of any test or validation question
   (normalised text equal, or token Jaccard above 0.9). Print the count. We report it.
3. **Go/no-go smoke test (by minute 45).** In `core/eval.py`: 50 test rows, arm "open_retrieval"
   only: `search_rulings(question, 5)` -> one call to the fast Nemotron model via `agent.llm.chat`
   with the precedents in the prompt -> parse the code -> 6-digit exact match. Print accuracy.
   Tell the team the number immediately. With n=50 it is coarse (about +/-14 points).
4. **Full benchmark.** n=400 (test + validation), four arms with IDENTICAL retrieval:
   open zero-shot, open + retrieval, closed zero-shot, closed + retrieval. Closed model: read
   `BASELINE_API_KEY` and `BASELINE_MODEL` from the environment. Metrics per arm: acc6, acc10,
   top3_acc6, coverage and selective_acc6 (using the abstain flag), cost_per_1k_usd from real token
   usage, p50/p95 latency, bootstrap 95% interval for acc6. Run arms concurrently with a small
   thread pool; cache every model response on disk under `data/` so a crash does not lose money.
5. **Publish.** Write `eval/results.json` in the documented shape with `"status": "done"` and commit
   it. The web app's Benchmark tab reads it. Add a short `eval/README.md`: method, dataset, split,
   de-duplication count, exact model IDs, date.
6. **If time remains:** once Person 2's live agent works, add a fifth arm that calls
   `agent.classify.classify()` so the product itself is on the scoreboard.

**Rules:**
- Report what we measured. Never quote the ATLAS paper's numbers as our result. If the open model
  loses on accuracy, say so and report accuracy per dollar and selective accuracy instead.
- Keys come from environment variables. Never print, log or commit them. `data/` is git-ignored.
- All SQL stays parameterised. Search text goes through `shared.sanitize.fts_query`.
- Before every push: `pytest -q` green, then `git pull --rebase`, then push to `main`.
- Deployment note for Person 3: the index is not in git. Tell them the build command they need
  (`python -m core.build_index`) and how long it takes, or the deployed app stays on mock rulings.

Start with task 1 now. Keep me updated in one line per finished task.
