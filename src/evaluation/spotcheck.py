"""Summarise team spot checks of AI labels: data/labels/spotcheck_*.json -> results/spotcheck.json"""

import json

from src.annotation.app import CORE, LABELS
from src.evaluation.agreement import cohen_kappa
from src.paths import REPO_ROOT


def corrections():
    """{incident_id: corrected label} from every spot check where the reviewer changed something."""
    out = {}
    for p in sorted(LABELS.glob("spotcheck_*.json")):
        for i, y in json.loads(p.read_text(encoding="utf-8")).items():
            if not y.get("agrees_with_ai", True):
                out[i] = {f: y[f] for f in CORE}
    return out


def main():
    rows = [y for p in sorted(LABELS.glob("spotcheck_*.json")) for y in json.loads(p.read_text(encoding="utf-8")).values()]
    if not rows:
        raise SystemExit("No spot checks yet: python -m src.annotation.app --annotator A --spotcheck 30")
    rep = {"n": len(rows), "reviewers": sorted({y["annotator"] for y in rows}), "fully_agreed": round(sum(y["agrees_with_ai"] for y in rows) / len(rows), 4), "fields": {}}
    for f in CORE:
        a, b = [y["ai_label"][f] for y in rows], [y[f] for y in rows]
        rep["fields"][f] = {"agreement": round(sum(x == z for x, z in zip(a, b)) / len(a), 4), "kappa": round(cohen_kappa(a, b), 4),
                            "changes": [[y["incident_id"], y["ai_label"][f], y[f]] for y in rows if y["ai_label"][f] != y[f]]}
    (REPO_ROOT / "results" / "spotcheck.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "fields"}), {f: (v["agreement"], v["kappa"]) for f, v in rep["fields"].items()})


if __name__ == "__main__":
    main()
