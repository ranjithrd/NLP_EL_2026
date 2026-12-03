"""Load label sets with their provenance.

  silver : produced by an LLM (Claude) reading each incident. NOT human gold.
  human  : data/labels/<set>_{A,B,adjudicated}.json from the annotation tool.
"""

import json

from src.paths import DATA_DIR


def incidents():
    with open(DATA_DIR / "processed" / "incidents.jsonl", encoding="utf-8") as f:
        return {x["incident_id"]: x for x in map(json.loads, f)}


def samples():
    return json.loads((DATA_DIR / "processed" / "samples.json").read_text(encoding="utf-8"))


def silver():
    with open(DATA_DIR / "labels" / "silver_llm.json", encoding="utf-8") as f:
        return json.load(f)["labels"]


def silver_split():
    """Fixed dev/test halves of the silver set (alternating in sample order)."""
    ids = [s["incident_id"] for s in samples()["silver"]]
    return ids[::2], ids[1::2]


def human():
    """Final human labels from pilot, agreement and main. Locked test is never loaded here.

    Adjudicated labels win; otherwise A and B must agree on every core field, except that
    'main' is single-labelled by design. Returns {incident_id: label} (possibly empty).
    """
    from src.annotation.app import CORE, read_labels
    out = {}
    for s in ("pilot", "agreement", "main"):
        a, b, adj = read_labels(s, "A"), read_labels(s, "B"), read_labels(s, "adjudicated")
        for i in {*a, *b, *adj}:
            if i in adj:
                out[i] = adj[i]
            elif i in a and i in b:
                if all(a[i][f] == b[i][f] for f in CORE):
                    out[i] = a[i]
            elif s == "main":
                out[i] = a.get(i) or b.get(i)
    return out


def ai(sets=("pilot", "agreement", "main")):
    """AI labels (Claude) for the sampled sets, plus the 200 silver labels. Spot checks in spotcheck_*.json."""
    out = {}
    for s in sets:
        p = DATA_DIR / "labels" / f"{s}_ai.json"
        if p.exists():
            out.update(json.loads(p.read_text(encoding="utf-8"))["labels"])
    from src.evaluation.spotcheck import corrections
    for i, fix in corrections().items():  # team corrections override the AI label
        if i in out:
            out[i] = {**out[i], **fix, "corrected_by_team": True}
    return out


def ai_dev():
    """Everything AI-labelled except the locked test set: silver + pilot + agreement + main."""
    return {**silver(), **ai()}


def ai_test():
    return ai(("locked_test",))


def ai_rest():
    """AI labels for the 4,060 analysable incidents outside the sampled sets (data/labels/rest_ai.json)."""
    p = DATA_DIR / "labels" / "rest_ai.json"
    return json.loads(p.read_text(encoding="utf-8"))["labels"] if p.exists() else {}


def ai_all():
    """Every AI label: the 910 sampled/silver labels plus the rest of the dataset."""
    return {**ai_rest(), **ai_dev(), **ai_test()}


def get_labels(source):
    lab = silver() if source == "silver" else ai_dev() if source == "ai" else human()
    if not lab:
        raise SystemExit("No human labels yet: run src.annotation.app first, or use --labels silver.")
    return lab
