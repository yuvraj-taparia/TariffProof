# Benchmark

`results.json` in this folder is what the web app's Benchmark tab shows. It is written by
`python -m core.eval` and contains only numbers that were measured.

## Method

- **Data:** the CROSS Rulings HTS dataset (U.S. CBP rulings, Apache-2.0, see `core/data/README.md`).
- **Held-out set:** the dataset's own test and validation splits, 400 rulings, in `heldout.jsonl.gz`.
  They are never indexed.
- **Search index:** the train split only.
- **Leakage control:** before indexing, every train ruling whose question is the same as, or a
  near-duplicate of (token Jaccard above 0.9), a held-out question was removed. Counts are in
  `core/data/stats.json` and repeated in `results.json`. Without this step the published split
  lets a retrieval system look up near-copies of test questions.
- **Gold label:** the ruling's primary HTS code. Some rulings list several codes;
  `acc6_any_listed_code` shows the score when any listed code counts.
- **Metrics:** exact match on the first 6 digits (the globally harmonised HS level, our product
  scope), on all 10 digits (US-specific) and on 4 digits (heading). `acc6_ci` is a 95% bootstrap
  interval. With n = 400 expect roughly plus or minus 5 points.
- **Retrieval settings:** SQLite FTS5 BM25, question weighted 2x over the reasoning text. That
  weight was picked after comparing six settings on the validation split only; they differed by
  at most 6 points of top-1 accuracy there (0.485 to 0.545, n = 200), which is within noise. The
  reported number covers test + validation.

## Arms

| Arm | What it is | State |
|---|---|---|
| `bm25_top1_no_model` | code of the best-matching precedent, no model | measured |
| `open_zero_shot` | Nemotron on Nebius Token Factory, no retrieval | needs `NEBIUS_API_KEY` |
| `open_retrieval` | Nemotron + the top-5 precedents | needs `NEBIUS_API_KEY` |
| `closed_zero_shot` | closed baseline model, no retrieval | needs `BASELINE_API_KEY`, `BASELINE_MODEL` |
| `closed_retrieval` | closed baseline + the same top-5 precedents | needs `BASELINE_API_KEY`, `BASELINE_MODEL` |

Every model arm gets identical precedents, so a difference between `open_retrieval` and
`closed_retrieval` is a difference between the models, not between the retrieval setups.

## Run it

```bash
python -m core.eval --arm retrieval --n 400          # no key needed
python -m core.eval --arm open_retrieval --n 50      # go/no-go smoke test
python -m core.eval --arm all --n 400                # every arm that has a key
```

For the closed baseline set `BASELINE_API_KEY`, `BASELINE_MODEL`, optionally `BASELINE_BASE_URL`
(any OpenAI-compatible endpoint) and `BASELINE_PRICE_IN` / `BASELINE_PRICE_OUT` in USD per 1M
tokens so cost per 1,000 items can be reported. Responses are cached under `data/eval_cache/`.

## What is not measured yet

- No model arm has been run. The model code paths are covered by a fake-model test only.
- The full product agent (tool loop, abstention, escalation) is not on the scoreboard yet.
- The published ATLAS numbers (fine-tuned Llama 40.0% / 57.5%, GPT-5-Thinking 25.0% / 55.5% on
  the 200 test rulings) are context from the dataset authors. They are not our results and were
  measured without our de-duplication step.
