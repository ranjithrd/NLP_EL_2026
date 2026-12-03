"""Train on all AI-labelled dev incidents, predict the locked test set once.

    python -m src.models.holdout_models --model distilbert   # or setfit
Writes results/holdout_<model>.json with per-incident predictions for final_eval.
"""

import argparse
import json
import time

import numpy as np

from src.evaluation.labels import ai_dev, ai_test, incidents
from src.models.experiments import RESULTS, mask_company, score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["distilbert", "setfit"], required=True)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--max-length", type=int, default=192)
    a = ap.parse_args()
    inc, dev, test = incidents(), ai_dev(), ai_test()
    tr, te = list(dev), list(test)
    Xtr, ytr = [mask_company(inc[i]) for i in tr], [int(dev[i]["cause_stated"]) for i in tr]
    Xte, yte = [mask_company(inc[i]) for i in te], [int(test[i]["cause_stated"]) for i in te]
    t0 = time.time()
    if a.model == "distilbert":
        import torch
        from src.models.finetune import train_predict
        dev_ = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
        p = train_predict("distilbert-base-uncased", Xtr, ytr, Xte, 0, a.epochs, dev_, a.max_length)
    else:
        import torch
        from sklearn.linear_model import LogisticRegression
        from transformers import AutoModel, AutoTokenizer, set_seed
        from src.models.setfit_model import NAME, emb
        set_seed(0)
        rng = np.random.default_rng(0)
        dev_ = "mps" if torch.backends.mps.is_available() else "cpu"
        tok = AutoTokenizer.from_pretrained(NAME)
        tok.truncation_side = "left"
        m = AutoModel.from_pretrained(NAME).to(dev_).train()
        opt = torch.optim.AdamW(m.parameters(), lr=2e-5)
        few = {c: rng.permutation([k for k in range(len(ytr)) if ytr[k] == c])[:64] for c in (0, 1)}
        pairs = [(rng.choice(few[c]), rng.choice(few[c] if n % 2 == 0 else few[1 - c]), float(n % 2 == 0)) for n in range(480) for c in [rng.integers(2)]]
        for n in range(0, len(pairs), 8):
            q = pairs[n:n + 8]
            z = (emb(m, tok, [Xtr[i] for i, _, _ in q], dev_, 160) * emb(m, tok, [Xtr[j] for _, j, _ in q], dev_, 160)).sum(1)
            ((z - torch.tensor([t for *_, t in q], device=dev_, dtype=torch.float32)) ** 2).mean().backward()
            opt.step(); opt.zero_grad()
        m.eval()
        with torch.no_grad():
            E = lambda X: np.vstack([emb(m, tok, X[n:n + 16], dev_, 160).cpu().numpy() for n in range(0, len(X), 16)])
            p = LogisticRegression(class_weight="balanced", max_iter=1000).fit(E(Xtr), ytr).predict(E(Xte)).tolist()
    out = {"model": a.model, "train_n": len(tr), "test_n": len(te), "seconds": round(time.time() - t0), "disclosure": score(yte, p),
           "predictions": {i: bool(v) for i, v in zip(te, p)}}
    (RESULTS / f"holdout_{a.model}.json").write_text(json.dumps(out, indent=1))
    print(a.model, out["disclosure"]["accuracy"], out["disclosure"]["kappa"], out["seconds"], "s")


if __name__ == "__main__":
    main()
