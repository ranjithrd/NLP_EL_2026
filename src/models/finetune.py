"""Fine-tune a transformer for incident-level disclosure with grouped CV.

    python -m src.models.finetune --model distilbert-base-uncased --seeds 0
"""

import argparse
import json
import time

import numpy as np
import torch
from sklearn.model_selection import StratifiedGroupKFold
from transformers import AutoModelForSequenceClassification, AutoTokenizer, set_seed

from src.evaluation.labels import incidents, silver, silver_split
from src.models.experiments import RESULTS, mask_company, score


def train_predict(name, xtr, ytr, xte, seed, epochs, dev, max_length=320):
    set_seed(seed)
    tok = AutoTokenizer.from_pretrained(name)
    tok.truncation_side = "left"  # the resolving update carries most causes
    m = AutoModelForSequenceClassification.from_pretrained(name, num_labels=2).to(dev)
    opt = torch.optim.AdamW(m.parameters(), lr=3e-5, weight_decay=0.01)
    w = torch.tensor([len(ytr) / (2 * max(1, (np.array(ytr) == c).sum())) for c in (0, 1)], dtype=torch.float32, device=dev)
    enc = lambda t: tok(t, truncation=True, max_length=max_length, padding=True, return_tensors="pt").to(dev)
    rng = np.random.default_rng(seed)
    m.train()
    for _ in range(epochs):
        order = rng.permutation(len(xtr))
        for i in range(0, len(order), 8):
            k = order[i:i + 8]
            loss = torch.nn.functional.cross_entropy(m(**enc([xtr[j] for j in k])).logits, torch.tensor([ytr[j] for j in k], device=dev), weight=w)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
            opt.step()
            opt.zero_grad()
    m.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(xte), 16):
            out += m(**enc(xte[i:i + 16])).logits.argmax(1).tolist()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="distilbert-base-uncased")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--max-length", type=int, default=320)
    a = ap.parse_args()
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    inc, lab = incidents(), silver()
    ids = list(lab)
    X, y, g = [mask_company(inc[i]) for i in ids], [int(lab[i]["cause_stated"]) for i in ids], [inc[i]["cluster"] for i in ids]
    test = set(silver_split()[1])
    T = [k for k, i in enumerate(ids) if i in test]
    runs = []
    for s in a.seeds:
        p, t0 = [None] * len(y), time.time()
        for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=s).split(X, y, g):
            for k, v in zip(te, train_predict(a.model, [X[j] for j in tr], [y[j] for j in tr], [X[j] for j in te], s, a.epochs, dev, a.max_length)):
                p[k] = v
            print("fold done", sum(v is not None for v in p), "of", len(p), round(time.time() - t0), "s", flush=True)
        runs.append({"seed": s, "all_cv": score(y, p), "test_half": score([y[k] for k in T], [p[k] for k in T]), "seconds": round(time.time() - t0)})
        print(s, runs[-1]["all_cv"]["macro_f1"], runs[-1]["seconds"], flush=True)
    agg = {k: {"mean": round(float(np.mean([r["all_cv"][k] for r in runs])), 4), "sd": round(float(np.std([r["all_cv"][k] for r in runs], ddof=1)), 4) if len(runs) > 1 else None} for k in ("accuracy", "macro_f1", "kappa")}
    (RESULTS / f"finetune_{a.model.split('/')[-1]}_silver.json").write_text(json.dumps({"labels": "silver (LLM annotator)", "task": "disclosure, company masked, grouped 5-fold", "model": a.model, "epochs": a.epochs, "max_length": a.max_length, "summary": agg, "runs": runs}, indent=1))


if __name__ == "__main__":
    main()
