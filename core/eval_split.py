"""Re-score cached benchmark answers on one split only. Costs nothing: it reads the cache.

    python -m core.eval_split test          (the 200 rulings the ATLAS paper reports on)
    python -m core.eval_split validation

Use it to put our numbers next to published ones for the same 200 test rulings. Published
figures are other people's measurements: always label them as such.
"""
import json
import sys

from core import eval as ev
from core import search


def main() -> None:
    split = sys.argv[1] if len(sys.argv) > 1 else "test"
    search.ensure_index()
    rows = [row for row in ev.load_heldout(400) if row.get("split") == split]
    print(f"split={split} n={len(rows)}")

    def no_call(_messages):
        raise RuntimeError("not cached")

    out = [ev.retrieval_arm(rows)]
    from agent import llm
    for name in ("open_zero_shot", "open_retrieval"):
        out.append(ev.run_model_arm(name, llm.fast_model(), rows, no_call, use_retrieval=name.endswith("_retrieval")))
    for arm in out:
        print(json.dumps({k: arm.get(k) for k in ("name", "n", "acc6", "acc6_ci", "acc10", "errors")}))


if __name__ == "__main__":
    main()
