"""SetFit baseline: contrastive fine-tuning of a small sentence encoder, then a linear head.

    python -m src.models.setfit_model --labels silver --shots 16 --seeds 0
Implemented directly (Tunstall et al. style pairs, cosine loss) to avoid version conflicts
between setfit and transformers. Incident-level disclosure, grouped 5-fold CV.
"""

import argparse
import json
import time

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from transformers import AutoModel, AutoTokenizer, set_seed

from src.evaluation.labels import get_labels, incidents, silver_split
from src.models.experiments import RESULTS, mask_company, score

NAME = "sentence-transformers/all-MiniLM-L6-v2"


def emb(m, tok, texts, dev, ml):
    b = tok(texts, padding=True, truncation=True, max_length=ml, return_tensors="pt").to(dev)
    h, k = m(**b).last_hidden_state, b["attention_mask"].unsqueeze(-1)
    return torch.nn.functional.normalize((h * k).sum(1) / k.sum(1), dim=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", choices=["silver", "human"], default="silver")
    ap.add_argument("--shots", type=int, default=16, help="training incidents per class for the contrastive step")
    ap.add_argument("--pairs", type=int, default=240)
    ap.add_argument("--max-length", type=int, default=160)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    a = ap.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    inc, lab = incidents(), get_labels(a.labels)
    ids = list(lab)
    X, y, g = [mask_company(inc[i]) for i in ids], np.array([int(lab[i]["cause_stated"]) for i in ids]), [inc[i]["cluster"] for i in ids]
    T = [k for k, i in enumerate(ids) if a.labels == "human" or i in set(silver_split()[1])]
    runs = []
    for s in a.seeds:
        p, t0 = np.zeros(len(y), int), time.time()
        for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=s).split(X, y, g):
            set_seed(s)
            rng = np.random.default_rng(s)
            tok = AutoTokenizer.from_pretrained(NAME)
            tok.truncation_side = "left"
            m = AutoModel.from_pretrained(NAME).to(dev).train()
            opt = torch.optim.AdamW(m.parameters(), lr=2e-5)
            few = {c: rng.permutation([k for k in tr if y[k] == c])[:a.shots] for c in (0, 1)}
            pairs = []
            for n in range(a.pairs):
                c = rng.integers(2)
                i = rng.choice(few[c])
                same = n % 2 == 0
                pairs.append((i, rng.choice(few[c] if same else few[1 - c]), float(same)))
            for n in range(0, len(pairs), 8):
                q = pairs[n:n + 8]
                z = (emb(m, tok, [X[i] for i, _, _ in q], dev, a.max_length) * emb(m, tok, [X[j] for _, j, _ in q], dev, a.max_length)).sum(1)
                loss = ((z - torch.tensor([t for *_, t in q], device=dev, dtype=torch.float32)) ** 2).mean()
                loss.backward(); opt.step(); opt.zero_grad()
            m.eval()
            with torch.no_grad():
                E = np.vstack([emb(m, tok, X[n:n + 16], dev, a.max_length).cpu().numpy() for n in range(0, len(X), 16)])
            p[te] = LogisticRegression(class_weight="balanced", max_iter=1000).fit(E[tr], y[tr]).predict(E[te])
            print("fold", round(time.time() - t0), "s", flush=True)
        runs.append({"seed": s, "all_cv": score(y.tolist(), p.tolist()), "test_half": score([int(y[k]) for k in T], [int(p[k]) for k in T])})
        print(s, runs[-1]["test_half"]["accuracy"], runs[-1]["test_half"]["kappa"])
    (RESULTS / f"setfit_{a.labels}.json").write_text(json.dumps({"labels": a.labels, "args": vars(a), "runs": runs}, indent=1))


if __name__ == "__main__":
    main()
