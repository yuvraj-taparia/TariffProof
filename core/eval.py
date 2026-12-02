"""Benchmark: the proof for "measurable model advantage". Owner: Person 1.

Run:  python -m core.eval --n 50      (go/no-go smoke test, minute 45)
      python -m core.eval --n 400     (full run: test + validation split)

PLACEHOLDER. Nothing here is implemented yet. Writes eval/results.json, which the web app's
Benchmark tab reads through GET /api/eval.

Arms (same retrieval for every model, that is the whole point):
    1. open_zero_shot        MODEL_FAST, no retrieval
    2. open_retrieval        MODEL_FAST + search_rulings top-5      <- the product
    3. closed_zero_shot      BASELINE_MODEL, no retrieval
    4. closed_retrieval      BASELINE_MODEL + the same top-5

Metrics per arm: acc6 (6-digit exact match), acc10, top3_acc6, selective accuracy
(accuracy on the share where abstain is false, plus that share), cost_per_1k_usd,
p50_ms, p95_ms, and a bootstrap 95% interval for acc6.

Rules:
    - Held-out rows only. The index is built from TRAIN with near-duplicates removed.
    - Report measured numbers. Do not quote the ATLAS paper's figures as our result.
    - BASELINE_API_KEY comes from the environment and is never committed or deployed.

results.json shape:
    {
      "status": "done", "n": 400, "dataset": "...", "generated_at": "ISO date", "note": "...",
      "arms": [
        {"name": "open_retrieval", "model": "...", "acc6": 0.0, "acc6_ci": [0.0, 0.0],
         "acc10": 0.0, "top3_acc6": 0.0, "coverage": 0.0, "selective_acc6": 0.0,
         "cost_per_1k_usd": 0.0, "p50_ms": 0, "p95_ms": 0}
      ]
    }
"""
import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="TariffProof benchmark")
    parser.add_argument("--n", type=int, default=50)
    parser.parse_args()
    raise NotImplementedError("TODO(Person 1): implement the benchmark, see module docstring")


if __name__ == "__main__":
    main()
