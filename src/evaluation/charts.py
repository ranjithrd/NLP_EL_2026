"""Static charts for the report and slides: results/figures/*.png (light, 200 dpi).

    python -m src.evaluation.charts
Palette: reference dataviz palette (validated: slots 1-3 pass CVD; aqua needs direct labels, which every chart has).
"""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.paths import REPO_ROOT

R = REPO_ROOT / "results"
OUT = R / "figures"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
SEQ = ["#86b6ef", "#3987e5", "#1c5cab"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": MUTED, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})


def save(fig, name, note):
    fig.text(0.01, 0.01, note, fontsize=7.5, color=MUTED, ha="left", va="bottom")
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


def bars_h(ax, labels, vals, color=BLUE, lo=None, hi=None, fmt="{:.0%}", xmax=1):
    y = range(len(labels))[::-1]
    ax.barh(list(y), vals, color=color, height=0.62, edgecolor=SURF, linewidth=2)
    if lo is not None:
        ax.errorbar(vals, list(y), xerr=[[v - l for v, l in zip(vals, lo)], [h - v for v, h in zip(vals, hi)]], fmt="none", ecolor=INK2, elinewidth=1, capsize=2)
    for yy, v, h in zip(y, vals, hi if hi is not None else vals):
        ax.text(h + xmax * 0.012, yy, fmt.format(v), va="center", fontsize=8.5, color=INK)
    ax.set_yticks(list(y), labels)
    ax.set_xlim(0, xmax * 1.12)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    f = json.loads((R / "final_eval.json").read_text())
    pop, ws = f["population"], f["weighted_shares"]
    note = "Labels: AI-generated (Claude), team spot-checked. Population figures: sentence pipeline on 4,970 incidents."

    # 1 companies
    C = sorted(((c, v) for c, v in pop["companies"].items() if v["ranked"]), key=lambda z: z[1]["rate"])[::-1]
    fig, ax = plt.subplots(figsize=(7, 7.2))
    bars_h(ax, [c for c, _ in C], [v["rate"] for _, v in C], lo=[v["ci95"][0] for _, v in C], hi=[v["ci95"][1] for _, v in C])
    ax.set_xlabel("Share of incidents whose updates state a cause (95% Wilson interval)")
    ax.set_title("How often each company states a cause", loc="left", fontsize=12, color=INK)
    save(fig, "companies_disclosure.png", note + " Companies with ≥30 incidents and a three-year history.")

    # 2 systems, three tasks
    tasks = [("disclosure", "kappa", "Cause stated? (κ)"), ("locus", "kappa", "Who is responsible? (κ)"), ("specificity", "qwk", "How specific? (weighted κ)")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), sharey=False)
    for ax, (t, m, title) in zip(axes, tasks):
        S = [(n, v[m]) for n, v in f[t].items() if n not in ("sentence pipeline (no context)", "TF-IDF + LR (company visible)")]
        S.sort(key=lambda z: z[1])
        names = [n.replace(" (inherited)", "").replace("TF-IDF + LR (company masked)", "TF-IDF + LR").replace(" (±1 context)", "").replace(" (two-stage)", "") for n, _ in S][::-1]
        bars_h(ax, names, [max(v, 0) for _, v in S][::-1], fmt="{:.2f}", xmax=1)
        ax.set_title(title, loc="left", fontsize=11, color=INK)
    fig.suptitle("Agreement with held-out labels (120 incidents)", x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    save(fig, "systems_comparison.png", "Labels: AI-generated (Claude), team spot-checked. Higher is better; 0 = chance.")

    # 3 who and how specific
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 3.4))
    lg = ws["locus_given_cause"]
    parts = [("Internal", lg["internal"], BLUE), ("External", lg["external"], ORANGE), ("Unclear or mixed", lg["unclear"] + lg["mixed"], AQUA)]
    left = 0
    for name, v, col in parts:
        a1.barh([0], [v], left=left, color=col, height=0.5, edgecolor=SURF, linewidth=2)
        if v > 0.06:
            a1.text(left + v / 2, 0, f"{name}\n{v:.0%}", ha="center", va="center", color="#ffffff", fontsize=9)
        else:
            a1.text(1.015, 0, f"{name}\n{v:.0%}", ha="left", va="center", color=INK2, fontsize=8.5)
        left += v
    a1.set_xlim(0, 1.22); a1.set_yticks([]); a1.set_xticks([]); a1.spines["left"].set_visible(False); a1.spines["bottom"].set_visible(False)
    a1.set_title("When a cause is stated, who is responsible?", loc="left", fontsize=11, color=INK)
    sg = ws["specificity_given_cause"]
    lab = ["1\ncategory only", "2\nnamed component", "3\nmechanism + trigger"]
    a2.bar(lab, [sg["1"], sg["2"], sg["3"]], color=SEQ, edgecolor=SURF, linewidth=2, width=0.6)
    for k, v in enumerate([sg["1"], sg["2"], sg["3"]]):
        a2.text(k, v + 0.01, f"{v:.0%}", ha="center", fontsize=9, color=INK)
    a2.set_ylim(0, 0.62); a2.set_yticks([]); a2.spines["left"].set_visible(False)
    a2.set_title("How specific are stated causes?", loc="left", fontsize=11, color=INK)
    save(fig, "who_and_how_specific.png", "Weighted shares from 910 AI-labelled incidents (sampling weights applied).")

    # 4 drivers
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4))
    for ax, (key, title, order) in zip(axes, [("by_updates", "By number of updates", ["1", "2-3", "4-6", "7+"]), ("by_impact", "By declared impact", ["none", "minor", "major", "critical"]),
                                               ("by_year_excluding_github", "By year (excluding GitHub)", ["2024", "2025", "2026"])]):
        d = pop[key]
        v = [d[k]["rate"] for k in order]
        ax.bar(order, v, color=BLUE, width=0.6, edgecolor=SURF, linewidth=2)
        ax.errorbar(range(len(order)), v, yerr=[[x - d[k]["ci95"][0] for x, k in zip(v, order)], [d[k]["ci95"][1] - x for x, k in zip(v, order)]], fmt="none", ecolor=INK2, elinewidth=1, capsize=2)
        for k, x in enumerate(v):
            ax.text(k, d[order[k]]["ci95"][1] + 0.015, f"{x:.0%}", ha="center", fontsize=8.5, color=INK)
        ax.set_ylim(0, max(d[k]["ci95"][1] for k in order) * 1.25); ax.set_yticks([]); ax.spines["left"].set_visible(False)
        ax.set_title(title, loc="left", fontsize=11, color=INK)
    fig.suptitle("Share of incidents stating a cause", x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    save(fig, "disclosure_drivers.png", note)
    print("wrote", sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
