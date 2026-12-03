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


def get_labels(source):
    lab = silver() if source == "silver" else human()
    if not lab:
        raise SystemExit("No human labels yet: run src.annotation.app first, or use --labels silver.")
    return lab
