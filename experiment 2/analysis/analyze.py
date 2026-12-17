#!/usr/bin/env python3
"""Analysis for Assignment 2 (unified vs side-by-side diff).

Usage: python3 analysis/analyze.py [data_dir]     (default: data/, one CSV per participant)

Accuracy and speed are analysed separately, per track (code / text) and overall.
  * Accuracy  : share of correct answers per participant and layout (paired Wilcoxon signed-rank test).
                Also split by modification type: 'incorrect modifications' = detecting unintended changes.
  * Speed     : median response time per participant and layout, correct answers only,
                trials with rt < 500 ms or > 120 s dropped (paired Wilcoxon signed-rank test).
Outputs go to results/ (summary.txt, fig_accuracy.png, fig_rt.png).
"""
import glob, os, sys
import numpy as np, pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA = sys.argv[1] if len(sys.argv) > 1 else "data"
OUT = "results"; os.makedirs(OUT, exist_ok=True)
MIN_RT, MAX_RT = 500, 120_000          # ms; documented exclusion rule for response times
LAY = {"U": "unified", "S": "side-by-side"}

files = glob.glob(os.path.join(DATA, "*.csv"))
if not files:
    sys.exit(f"No CSV files found in {DATA}/")
df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True).drop_duplicates(["participant_id", "trial"])
df["layout"] = df["layout"].map(LAY)
log = []
def say(s=""): print(s); log.append(s)

say(f"Participants: {df.participant_id.nunique()} (per track: {df.groupby('track').participant_id.nunique().to_dict()})")
say(f"Groups: {df.drop_duplicates('participant_id').group.value_counts().to_dict()}  Trials: {len(df)}")

def paired(wide, label):
    """wide: one row per participant, columns 'unified' and 'side-by-side'."""
    w = wide.dropna()
    d = w["side-by-side"] - w["unified"]
    try:
        p = stats.wilcoxon(d).pvalue if (d != 0).any() else float("nan")
    except ValueError:
        p = float("nan")
    say(f"{label}: n={len(w)}  unified median={w['unified'].median():.3f}  side-by-side median={w['side-by-side'].median():.3f}  "
        f"median diff (SbS-U)={d.median():.3f}  Wilcoxon p={p:.3f}")

def table(d, value, agg="mean"):
    return d.groupby(["participant_id", "layout"])[value].agg(agg).unstack("layout")

tracks = [("all", df)] + [(t, df[df.track == t]) for t in ("code", "text")]
say("\n== ACCURACY (share correct per participant) ==")
for name, d in tracks:
    paired(table(d, "response_correct"), f"accuracy, {name}")
    paired(table(d[d.mod_correct == 0], "response_correct"), f"  detection of unintended changes, {name}")
    paired(table(d[d.mod_correct == 1], "response_correct"), f"  accepting correct modifications, {name}")

valid = df[(df.response_correct == 1) & df.rt_ms.between(MIN_RT, MAX_RT)]
say(f"\n== RESPONSE TIME (ms; correct answers only; kept {len(valid)} of {len(df)} trials) ==")
for name, d in [("all", valid)] + [(t, valid[valid.track == t]) for t in ("code", "text")]:
    paired(table(d, "rt_ms", "median"), f"median RT, {name}")

say("\n== Descriptive statistics per track and layout ==")
say(df.groupby(["track", "layout"]).agg(n=("trial", "size"), accuracy=("response_correct", "mean")).round(3).to_string())
say(valid.groupby(["track", "layout"]).rt_ms.describe()[["count", "min", "25%", "50%", "75%", "max"]].round(0).to_string())
open(os.path.join(OUT, "summary.txt"), "w").write("\n".join(log))

def slope_fig(value, agg, data, ylabel, fname):
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    for ax, t in zip(axes, ("code", "text")):
        w = table(data[data.track == t], value, agg).dropna()
        for _, r in w.iterrows():
            ax.plot([0, 1], [r["unified"], r["side-by-side"]], "o-", color="gray", alpha=.5)
        if len(w):
            ax.plot([0, 1], [w["unified"].median(), w["side-by-side"].median()], "s-", color="red", lw=3, label="median")
        ax.set_xticks([0, 1]); ax.set_xticklabels(["unified", "side-by-side"]); ax.set_title(f"{t} track (n={len(w)})")
    axes[0].set_ylabel(ylabel); axes[0].legend()
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fname), dpi=150); plt.close(fig)

slope_fig("response_correct", "mean", df, "accuracy per participant", "fig_accuracy.png")
slope_fig("rt_ms", "median", valid, "median response time (ms)", "fig_rt.png")
say("Wrote results/summary.txt, fig_accuracy.png, fig_rt.png")
