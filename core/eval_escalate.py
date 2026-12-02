"""Would it help to let the strong model decide before the agent asks the user a question?

    python -m core.eval_escalate

Today the agent returns a clarifying question as soon as the fast model asks one. This script
measures the alternative on the cached benchmark run: for every held-out ruling where the
agent asked a question, the strong model runs the same agent loop. It reports how often the
strong model clears the item and how often it is then right, and what that does to the
overall numbers. It also probes under-specified descriptions, where asking IS the right
answer, to see whether the strong model still asks. Measurement only: changes nothing live.
"""
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor

from core import eval as ev
from core import search

PROBES = ("Jacket", "Bottle", "Shoes", "Bag", "T-shirt", "Toy for children", "Gloves", "Cable")


def main() -> None:
    os.environ["TARIFFPROOF_MODE"] = "live"
    os.environ["CLASSIFY_CACHE"] = "0"
    search.ensure_index()
    from agent import classify as agent
    from agent import guard, llm

    fast, strong = llm.fast_model(), llm.strong_model()
    label = f"{fast} -> {strong}"
    rows = ev.load_heldout(400)

    cached = []
    for row in rows:
        key = hashlib.sha256(f"{ev.AGENT_ARM}|{label}|{row['question']}".encode("utf-8")).hexdigest()
        path = ev.CACHE_DIR / ev.AGENT_ARM / f"{key}.json"
        cached.append(json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None)
    have = [(row, rec) for row, rec in zip(rows, cached) if rec is not None]
    asked = [(row, rec) for row, rec in have if rec.get("asked")]
    print(f"cached agent answers: {len(have)} of {len(rows)}; agent asked a question on {len(asked)}")

    def hit(row, code) -> bool:
        return bool(code) and code[:6] == row["code"][:6]

    def strong_run(pair):
        row, _rec = pair
        try:
            checked = guard.enforce(agent._run_agent(row["question"], {}, strong), search.ruling_exists)
        except Exception as exc:
            return {"error": type(exc).__name__}
        return {"code": checked["code10"] or checked["code6"], "abstain": checked["abstain"],
                "asked": bool(checked["question"]), "cost": checked["cost_usd"]}

    with ThreadPoolExecutor(max_workers=6) as pool:
        second = list(pool.map(strong_run, asked))

    old_hits = sum(hit(row, rec["code"]) for row, rec in have)
    old_cleared = [(row, rec) for row, rec in have if not rec["abstain"] and rec["code"]]
    old_cleared_hits = sum(hit(row, rec["code"]) for row, rec in old_cleared)

    newly_cleared = newly_right = lost = still_asks = errors = 0
    new_hits, new_cleared, new_cleared_hits = old_hits, len(old_cleared), old_cleared_hits
    for (row, rec), res in zip(asked, second):
        if "error" in res:
            errors += 1
            continue
        if res["abstain"] or not res["code"]:
            still_asks += bool(res["asked"])
            continue                                    # behaviour unchanged: the question stays
        newly_cleared += 1
        right = hit(row, res["code"])
        newly_right += right
        was_hit = hit(row, rec["code"])                 # an abstained answer can still carry a code
        new_hits += int(right) - int(was_hit)
        lost += int(was_hit and not right)
        new_cleared += 1
        new_cleared_hits += right

    n = len(have)
    print(json.dumps({
        "asked_items": len(asked), "strong_cleared": newly_cleared, "strong_cleared_right": newly_right,
        "strong_still_asks": still_asks, "errors": errors, "hits_lost": lost,
        "acc6_before": round(old_hits / n, 4), "acc6_after": round(new_hits / n, 4),
        "coverage_before": round(len(old_cleared) / n, 4), "coverage_after": round(new_cleared / n, 4),
        "selective_before": round(old_cleared_hits / len(old_cleared), 4),
        "selective_after": round(new_cleared_hits / new_cleared, 4),
        "extra_cost_usd": round(sum(res.get("cost") or 0 for res in second), 4),
    }, indent=1))

    print("\nUnder-specified probes (asking or abstaining is the right behaviour):")
    def probe(text):
        first = guard.enforce(agent._run_agent(text, {}, fast), search.ruling_exists)
        out = {"text": text, "fast": "asks" if first["question"] else ("abstains" if first["abstain"] else f"answers {first['code6']}")}
        if first["abstain"]:
            again = guard.enforce(agent._run_agent(text, {}, strong), search.ruling_exists)
            out["strong"] = "asks" if again["question"] else ("abstains" if again["abstain"] else f"answers {again['code6']} conf {again['confidence']}")
        return out
    with ThreadPoolExecutor(max_workers=4) as pool:
        for line in pool.map(probe, PROBES):
            print(json.dumps(line))


if __name__ == "__main__":
    main()
