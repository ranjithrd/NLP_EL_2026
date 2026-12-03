"""Transformer models for every task, with checkpoints. Meant for a GPU (Colab).

    python -m src.models.transformer --task sentence --model roberta-base --labels human --seeds 0 1 2 3 4
Tasks: disclosure (incident) | sentence (cause sentence, +/-1 context) | locus | specificity
(both on cause sentences). Specificity uses a CORAL-style ordinal loss. Class weights,
grouped 5-fold CV, finished folds cached so an interrupted run resumes.
"""

import argparse
import json
import time

import numpy as np
import torch
from sklearn.model_selection import StratifiedGroupKFold
from torch import nn
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup, set_seed

from src.evaluation.labels import get_labels, incidents
from src.models.experiments import RESULTS, mask_company, score
from src.models.sentences import rows

LOCI = ["internal", "external", "mixed", "unclear"]


class Net(nn.Module):
    def __init__(self, name, n_out, ordinal):
        super().__init__()
        self.enc = AutoModel.from_pretrained(name)
        self.drop = nn.Dropout(0.1)
        h = self.enc.config.hidden_size
        self.ordinal = ordinal
        if ordinal:  # one shared score, n_out - 1 ordered thresholds
            self.w = nn.Linear(h, 1, bias=False)
            self.b = nn.Parameter(torch.linspace(0.5, -0.5, n_out - 1))
        else:
            self.out = nn.Linear(h, n_out)

    def forward(self, **b):
        v = self.drop(self.enc(**b).last_hidden_state[:, 0])
        return self.w(v) + self.b if self.ordinal else self.out(v)


def data(task, labels):
    inc, lab = incidents(), get_labels(labels)
    if task == "disclosure":
        ids = list(lab)
        return [(mask_company(inc[i]), None) for i in ids], [int(lab[i]["cause_stated"]) for i in ids], [inc[i]["cluster"] for i in ids], ["no", "yes"]
    R = rows(inc, lab)
    R = [dict(r, text=mask_company({"title": "", "text": r["text"], "company_id": r["id"].split(":")[0]})) for r in R]
    if task == "sentence":
        return [(r["text"], r["ctx"]) for r in R], [r["y"] for r in R], [r["group"] for r in R], ["no", "yes"]
    R = [r for r in R if r["y"]]
    if task == "locus":
        return [(r["text"], r["ctx"]) for r in R], [LOCI.index(r["locus"]) for r in R], [r["group"] for r in R], LOCI
    return [(r["text"], r["ctx"]) for r in R], [r["spec"] - 1 for r in R], [r["group"] for r in R], ["1", "2", "3"]


def fold(a, X, y, tr, te, n_out, seed, dev):
    set_seed(seed)
    tok = AutoTokenizer.from_pretrained(a.model)
    tok.truncation_side = "left" if a.task == "disclosure" else "right"
    ordinal = a.task == "specificity"
    m = Net(a.model, n_out, ordinal).to(dev)
    steps = a.epochs * int(np.ceil(len(tr) / a.batch / a.accum))
    opt = torch.optim.AdamW(m.parameters(), lr=a.lr, weight_decay=0.01)
    sch = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    cnt = np.bincount([y[k] for k in tr], minlength=n_out)
    w = torch.tensor(np.clip(len(tr) / (n_out * np.maximum(cnt, 1)), 0, 10), dtype=torch.float32, device=dev)

    def enc(ix):
        p = [X[k][1] for k in ix]
        args = ([X[k][0] for k in ix],) if p[0] is None else ([X[k][0] for k in ix], p)
        return tok(*args, truncation="longest_first", max_length=a.max_length, padding=True, return_tensors="pt").to(dev)

    rng = np.random.default_rng(seed)
    m.train()
    for _ in range(a.epochs):
        o = rng.permutation(tr)
        for n, i in enumerate(range(0, len(o), a.batch)):
            k = o[i:i + a.batch]
            t = torch.tensor([y[j] for j in k], device=dev)
            z = m(**enc(k))
            if ordinal:
                lv = torch.stack([(t > c).float() for c in range(n_out - 1)], 1)
                loss = (nn.functional.binary_cross_entropy_with_logits(z, lv, reduction="none").mean(1) * w[t]).mean()
            else:
                loss = nn.functional.cross_entropy(z, t, weight=w)
            (loss / a.accum).backward()
            if (n + 1) % a.accum == 0 or i + a.batch >= len(o):
                nn.utils.clip_grad_norm_(m.parameters(), 1.0)
                opt.step(); sch.step(); opt.zero_grad()
    m.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(te), 32):
            z = m(**enc(te[i:i + 32]))
            out += ((z > 0).sum(1) if ordinal else z.argmax(1)).tolist()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["disclosure", "sentence", "locus", "specificity"], required=True)
    ap.add_argument("--model", default="distilbert-base-uncased")
    ap.add_argument("--labels", choices=["silver", "human"], default="human")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--accum", type=int, default=1)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--max-length", type=int, default=384)
    a = ap.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    X, y, g, names = data(a.task, a.labels)
    tag = f"{a.task}_{a.model.split('/')[-1]}_{a.labels}"
    cache = RESULTS / "cache" / tag
    cache.mkdir(parents=True, exist_ok=True)
    runs = []
    for s in a.seeds:
        p, t0 = np.zeros(len(y), int), time.time()
        for f, (tr, te) in enumerate(StratifiedGroupKFold(5, shuffle=True, random_state=s).split(X, y, g)):
            c = cache / f"s{s}_f{f}_n{len(y)}_e{a.epochs}_l{a.max_length}.json"
            if not c.exists():
                c.write_text(json.dumps(fold(a, X, y, tr, te, len(names), s, dev)))
            p[te] = json.loads(c.read_text())
            print(tag, "seed", s, "fold", f, round(time.time() - t0), "s", flush=True)
        runs.append({"seed": s, **score([names[k] for k in y], [names[k] for k in p])} if a.task != "specificity" else {"seed": s, **score([k + 1 for k in y], [int(k) + 1 for k in p], True)})
    agg = {k: {"mean": float(np.mean([r[k] for r in runs])), "sd": float(np.std([r[k] for r in runs], ddof=1)) if len(runs) > 1 else None} for k in ("accuracy", "macro_f1", "kappa", "qwk") if k in runs[0]}
    (RESULTS / f"transformer_{tag}.json").write_text(json.dumps({"args": vars(a), "summary": agg, "runs": runs}, indent=1))
    print(agg)


if __name__ == "__main__":
    main()
