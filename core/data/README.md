# Bundled ruling corpus

`rulings.jsonl.gz` is the search corpus the app indexes on first start. One JSON object per line:
`id`, `question`, `answer`, `code`.

- **Source:** Hugging Face dataset `Dayanand314Krishna/cross_rulings_hts_dataset_for_tariffs`,
  the "CROSS Rulings HTS Dataset" maintained by Flexify.AI Inc. as part of the ATLAS research
  program (paper: arXiv 2509.18400). It is built from the U.S. Customs and Border Protection
  Rulings Online Search System (CROSS).
- **Licence:** Apache-2.0 (as stated on the dataset card).
- **What is in here:** the TRAIN split only. Rows whose question is a near-duplicate of a
  held-out (test or validation) question were removed, and rows without a parsable HTS code
  were skipped. Exact counts are in `stats.json`.
- **What was changed:** each ruling got a stable `id` (`CROSS-` + its row index in the original
  train file) and a `code` field (the ruling's primary HTS code, digits only). The question and
  answer text are unchanged. The dataset does not carry the original CBP ruling numbers, so the
  IDs shown in the app are ours, not CBP's.
- **Rebuild:** see `core/fetch_dataset.py`.

The held-out rulings live in `eval/heldout.jsonl.gz` and are never indexed.
