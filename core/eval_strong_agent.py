"""Would the agent be more accurate with the strong model as its main model?

    python -m core.eval_strong_agent

Runs the full agent with MODEL_FAST set to the strong model (so there is nothing to escalate
to) and compares it, per split, with the cached run of the shipped configuration. To keep the
comparison honest the decision is taken on the VALIDATION split; the TEST split is only run,
and only reported, if validation improves by at least 2 points. Writes nothing to
eval/results.json.
"""
import hashlib
import json
import os

from core import eval as ev
from core import search

MIN_GAIN = 0.02


def main() -> None:
    search.ensure_index()
    from agent import llm

    fast, strong = llm.fast_model(), llm.strong_model()
    shipped_label = f"{fast} -> {strong}"
    rows = ev.load_heldout(400)
    by_split = {name: [r for r in rows if r.get("split") == name] for name in ("validation", "test")}

    def shipped(subset: list[dict]) -> dict:
        hits = total = cleared = cleared_hits = 0
        cost = 0.0
        for row in subset:
            key = hashlib.sha256(f"{ev.AGENT_ARM}|{shipped_label}|{row['question']}".encode("utf-8")).hexdigest()
            path = ev.CACHE_DIR / ev.AGENT_ARM / f"{key}.json"
            if not path.is_file():
                continue
            rec = json.loads(path.read_text(encoding="utf-8"))
            total += 1
            right = bool(rec["code"]) and rec["code"][:6] == row["code"][:6]
            hits += right
            cost += rec.get("cost") or 0.0
            if not rec["abstain"] and rec["code"]:
                cleared += 1
                cleared_hits += right
        return {"n": total, "acc6": round(hits / total, 4), "coverage": round(cleared / total, 4),
                "selective_acc6": round(cleared_hits / cleared, 4), "cost_per_1k_usd": round(cost / total * 1000, 4)}

    def brief(arm: dict) -> dict:
        return {k: arm.get(k) for k in ("n", "acc6", "acc6_ci", "acc10", "coverage", "selective_acc6",
                                         "asked_question", "cost_per_1k_usd", "p50_ms", "p95_ms", "errors")}

    os.environ["MODEL_FAST"] = strong          # agent_arm labels and caches this run separately
    base_val = shipped(by_split["validation"])
    print("shipped agent, validation:", json.dumps(base_val))
    val = ev.agent_arm(by_split["validation"])
    print("strong-only agent, validation:", json.dumps(brief(val)))
    gain = val["acc6"] - base_val["acc6"]
    print(f"validation gain: {gain:+.4f}")
    if gain < MIN_GAIN:
        print(f"Gain below {MIN_GAIN:.2f}: test split not run. Keep the shipped configuration.")
        return
    print("shipped agent, test:", json.dumps(shipped(by_split["test"])))
    print("strong-only agent, test:", json.dumps(brief(ev.agent_arm(by_split["test"]))))


if __name__ == "__main__":
    main()
