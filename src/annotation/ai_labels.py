"""Store AI labels written in a compact code, one incident per entry.

Code per sample index:  N = no cause | K = cause claimed known, not stated |
"<locus> <subtype> <specificity> <c|h>" for a stated cause (c confirmed, h hedged).
Flags after a slash: i implied_internal, d deferred_to_postmortem, r cause_revised,
t transient, x planned or not an incident.  Example:  "7 internal none 2 c/r"
"""

import json
from datetime import date

from src.evaluation.labels import samples
from src.paths import DATA_DIR

PROVENANCE = ("AI labels: Claude (Opus 5.5) read each incident's status-page text and applied "
              "docs/annotation_guide_v2.md. Long incidents were read in excerpts, with the middle checked "
              "where a cause could be hidden. Not human annotation; team spot checks are stored in "
              "data/labels/spotcheck_*.json.")
FLAGS = {"i": "implied_internal", "d": "deferred_to_postmortem", "r": "cause_revised", "t": "transient", "x": "not_an_incident"}


def parse(code):
    core, _, fl = code.partition("/")
    p = core.split()
    y = {"cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0}
    if p[0] == "K":
        y["claims_known_unstated"] = True
    elif p[0] != "N":
        y.update(cause_stated=True, locus=p[0], external_subtype=p[1], specificity=int(p[2]), epistemic={"c": "confirmed", "h": "hedged"}[p[3]])
        assert y["locus"] in ("internal", "external", "mixed", "unclear") and 1 <= y["specificity"] <= 3
        assert (y["external_subtype"] != "none") == (y["locus"] in ("external", "mixed")) or y["locus"] == "mixed"
    for f in FLAGS.values():
        y[f] = False
    for c in fl.strip():
        y[FLAGS[c]] = True
    return y


def save(set_name, codes):
    """codes: {sample index: code}. Merges into data/labels/<set>_ai.json."""
    ids = [s["incident_id"] for s in samples()[set_name]]
    p = DATA_DIR / "labels" / f"{set_name}_ai.json"
    d = json.loads(p.read_text()) if p.exists() else {"provenance": PROVENANCE, "labels": {}}
    for n, code in codes.items():
        d["labels"][ids[n]] = {**parse(code), "annotator": "ai", "code": code, "labelled_on": str(date.today())}
    p.write_text(json.dumps(d, indent=1), encoding="utf-8")
    return len(d["labels"]), len(ids)


REST = DATA_DIR / "labels" / "rest_ai.json"


def save_ids(codes):
    """codes: {incident_id: code} for incidents outside the sampled sets -> data/labels/rest_ai.json."""
    d = json.loads(REST.read_text()) if REST.exists() else {"provenance": PROVENANCE + " Incidents outside the sampled sets; read with routine boilerplate sentences removed.", "labels": {}}
    for i, code in codes.items():
        d["labels"][i] = {**parse(code), "annotator": "ai", "code": code, "labelled_on": str(date.today())}
    REST.write_text(json.dumps(d, indent=1), encoding="utf-8")
    return len(d["labels"])
