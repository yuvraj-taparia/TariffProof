"""Quick accuracy experiments on the one-call pipeline. Measurement only, changes nothing live.

    python -m core.eval_experiments

Varies the number of retrieved precedents and the model. To avoid picking a winner on the
numbers we report, read the VALIDATION column to choose and the TEST column to report.
"""
import json

from core import eval as ev
from core import search


def ceiling(rows: list[dict], k: int) -> float:
    hits = 0
    for row in rows:
        codes = {hit["code"][:6] for hit in search.search_rulings(row["question"], k)}
        hits += row["code"][:6] in codes
    return round(hits / len(rows), 4)


def main() -> None:
    search.ensure_index()
    rows = ev.load_heldout(400)
    by_split = {name: [r for r in rows if r.get("split") == name] for name in ("validation", "test")}

    print("Retrieval ceiling (gold 6-digit code among the top-k precedents):")
    for k in (5, 10, 20):
        print(f"  k={k:2d}  validation={ceiling(by_split['validation'], k)}  test={ceiling(by_split['test'], k)}")

    from agent import llm

    def caller(model: str):
        def call(messages):
            message, cost = llm.chat(messages, model=model, max_tokens=300)
            return str(message.content or ""), cost
        return call

    configs = [
        ("fast_k5", llm.fast_model(), 5),
        ("fast_k10", llm.fast_model(), 10),
        ("fast_k20", llm.fast_model(), 20),
        ("strong_k5", llm.strong_model(), 5),
        ("strong_k10", llm.strong_model(), 10),
    ]
    print("\nOne call per item (model + top-k precedents):")
    for name, model, k in configs:
        ev.TOP_K = k
        line = {"config": name, "model": model, "k": k}
        for split, subset in by_split.items():
            arm = ev.run_model_arm(f"exp_{name}", model, subset, caller(model), use_retrieval=True)
            line[split] = {"acc6": arm["acc6"], "acc6_ci": arm["acc6_ci"], "acc10": arm["acc10"],
                           "cost_per_1k": arm["cost_per_1k_usd"], "p50_ms": arm["p50_ms"], "errors": arm["errors"]}
        print(json.dumps(line))


if __name__ == "__main__":
    main()
