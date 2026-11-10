#!/usr/bin/env python3
"""Analysis of the Bubble Inc. sorting experiment.

Reads every results/raw/fork_*.csv, and produces in results/:
  * summary_five_number.csv   five-number summary (+ mean, sd, n) per condition
  * summary_tables.md         the same, as Markdown tables (one per input type)
  * paired_ratios.csv         paired time ratios of each algorithm vs. WhileNeeded
  * scaling_slopes.csv        log-log slope of median time vs. n (empirical complexity)
  * fig_boxplots.png          box plots of all conditions
  * fig_scaling.png           median time vs. input size (log-log)
  * fig_ecdf.png              empirical CDFs at the largest input size
  * fig_drift_check.png       normalised time vs. trial order (warm-up / drift check)

Only raw data is read, so every number and figure can be regenerated.
"""
import glob
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "results", "raw")
OUT = os.path.join(ROOT, "results")

ALGS = ["BubbleSortUntilNoChange", "BubbleSortWhileNeeded", "BubbleSortPassPerItem"]
TYPES = ["RANDOM", "SORTED", "REVERSED", "NEARLY_SORTED", "FEW_UNIQUE"]
COLORS = {ALGS[0]: "#1f77b4", ALGS[1]: "#2ca02c", ALGS[2]: "#d62728"}
SHORT = {ALGS[0]: "UntilNoChange", ALGS[1]: "WhileNeeded", ALGS[2]: "PassPerItem"}


def load():
    files = sorted(glob.glob(os.path.join(RAW, "fork_*.csv")))
    if not files:
        raise SystemExit("No raw data found in %s - run ./run_experiment.sh first." % RAW)
    df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
    df["time_ms"] = df["time_ns"] / 1e6
    return df


def five_number(df):
    g = df.groupby(["input_type", "size", "algorithm"])["time_ms"]
    s = g.agg(
        n="count",
        min="min",
        q1=lambda x: x.quantile(0.25),
        median="median",
        q3=lambda x: x.quantile(0.75),
        max="max",
        mean="mean",
        sd="std",
    ).reset_index()
    s["input_type"] = pd.Categorical(s["input_type"], TYPES, ordered=True)
    s["algorithm"] = pd.Categorical(s["algorithm"], ALGS, ordered=True)
    return s.sort_values(["input_type", "size", "algorithm"]).reset_index(drop=True)


def fmt(x):
    return "%.4g" % x


def markdown_tables(s):
    lines = []
    for t in TYPES:
        sub = s[s["input_type"] == t]
        if sub.empty:
            continue
        lines.append("### Input type: %s (times in ms)\n" % t)
        lines.append("| n | Algorithm | N | Min | Q1 | Median | Q3 | Max |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for _, r in sub.iterrows():
            lines.append(
                "| %d | %s | %d | %s | %s | %s | %s | %s |"
                % (r["size"], SHORT[r["algorithm"]], r["n"], fmt(r["min"]), fmt(r["q1"]),
                   fmt(r["median"]), fmt(r["q3"]), fmt(r["max"]))
            )
        lines.append("")
    return "\n".join(lines)


def paired_ratios(df):
    """Same data was given to all algorithms for a (fork, rep, type, size), so ratios are paired."""
    wide = df.pivot_table(index=["input_type", "size", "fork", "rep"], columns="algorithm",
                          values="time_ms").reset_index()
    rows = []
    for (t, n), g in wide.groupby(["input_type", "size"]):
        for alg in (ALGS[0], ALGS[2]):
            r = g[alg] / g[ALGS[1]]
            rows.append({"input_type": t, "size": n, "ratio": "%s / WhileNeeded" % SHORT[alg],
                         "median": r.median(), "q1": r.quantile(0.25), "q3": r.quantile(0.75)})
    out = pd.DataFrame(rows)
    out["input_type"] = pd.Categorical(out["input_type"], TYPES, ordered=True)
    return out.sort_values(["input_type", "size", "ratio"]).reset_index(drop=True)


def scaling_slopes(s, min_size=500):
    rows = []
    for (t, a), g in s.groupby(["input_type", "algorithm"], observed=True):
        g = g[g["size"] >= min_size]
        if len(g) >= 2:
            slope = np.polyfit(np.log(g["size"]), np.log(g["median"]), 1)[0]
            rows.append({"input_type": t, "algorithm": a, "slope_loglog": slope,
                         "sizes_used": ",".join(map(str, g["size"]))})
    return pd.DataFrame(rows)


def fig_boxplots(df):
    sizes = sorted(df["size"].unique())
    fig, axes = plt.subplots(2, 3, figsize=(18, 9))
    for ax, t in zip(axes.flat, TYPES):
        for si, n in enumerate(sizes):
            for ai, a in enumerate(ALGS):
                vals = df[(df.input_type == t) & (df["size"] == n) & (df.algorithm == a)]["time_ms"]
                if vals.empty:
                    continue
                bp = ax.boxplot(vals, positions=[si + (ai - 1) * 0.27], widths=0.23, patch_artist=True,
                                showfliers=True, flierprops={"markersize": 2})
                bp["boxes"][0].set_facecolor(COLORS[a])
                for m in bp["medians"]:
                    m.set_color("black")
        ax.set_xticks(range(len(sizes)))
        ax.set_xticklabels(sizes)
        ax.set_yscale("log")
        ax.set_title(t)
        ax.set_xlabel("array size n")
        ax.set_ylabel("sorting time (ms, log scale)")
        ax.grid(True, axis="y", alpha=0.3)
    ax = axes.flat[-1]
    ax.axis("off")
    for a in ALGS:
        ax.plot([], [], "s", color=COLORS[a], label=SHORT[a])
    ax.legend(loc="center", fontsize=14, title="Algorithm")
    fig.suptitle("Sorting time by algorithm, input type and size")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_boxplots.png"), dpi=150)
    plt.close(fig)


def fig_scaling(s):
    fig, axes = plt.subplots(2, 3, figsize=(18, 9))
    for ax, t in zip(axes.flat, TYPES):
        for a in ALGS:
            g = s[(s.input_type == t) & (s.algorithm == a)]
            ax.plot(g["size"], g["median"], "o-", color=COLORS[a], label=SHORT[a])
            ax.fill_between(g["size"], g["q1"], g["q3"], color=COLORS[a], alpha=0.2)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(t)
        ax.set_xlabel("array size n (log)")
        ax.set_ylabel("median time (ms, log); band = IQR")
        ax.grid(True, which="both", alpha=0.3)
    axes.flat[-1].axis("off")
    h, l = axes.flat[0].get_legend_handles_labels()
    axes.flat[-1].legend(h, l, loc="center", fontsize=14, title="Algorithm")
    fig.suptitle("Scaling of sorting time with input size")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_scaling.png"), dpi=150)
    plt.close(fig)


def fig_ecdf(df):
    n = df["size"].max()
    fig, axes = plt.subplots(2, 3, figsize=(18, 9))
    for ax, t in zip(axes.flat, TYPES):
        for a in ALGS:
            v = np.sort(df[(df.input_type == t) & (df["size"] == n) & (df.algorithm == a)]["time_ms"].values)
            if len(v):
                ax.step(v, np.arange(1, len(v) + 1) / len(v), where="post", color=COLORS[a], label=SHORT[a])
        ax.set_xscale("log")
        ax.set_title("%s (n = %d)" % (t, n))
        ax.set_xlabel("sorting time (ms, log)")
        ax.set_ylabel("empirical CDF")
        ax.grid(True, which="both", alpha=0.3)
    axes.flat[-1].axis("off")
    h, l = axes.flat[0].get_legend_handles_labels()
    axes.flat[-1].legend(h, l, loc="center", fontsize=14, title="Algorithm")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_ecdf.png"), dpi=150)
    plt.close(fig)


def fig_drift(df):
    """Each time is divided by the median of its own condition; a flat line near 1 = no drift."""
    d = df.copy()
    d["rel"] = d["time_ms"] / d.groupby(["input_type", "size", "algorithm"])["time_ms"].transform("median")
    forks = sorted(d["fork"].unique())
    fig, axes = plt.subplots(1, len(forks), figsize=(4.5 * len(forks), 4), sharey=True, squeeze=False)
    for ax, f in zip(axes[0], forks):
        g = d[d.fork == f].sort_values("trial_index")
        ax.scatter(g["trial_index"], g["rel"], s=3, alpha=0.3, color="gray")
        roll = g["rel"].rolling(max(5, len(g) // 20), center=True).median()
        ax.plot(g["trial_index"], roll, color="red")
        ax.axhline(1, color="black", lw=0.8)
        ax.set_yscale("log")
        ax.set_title("fork %d" % f)
        ax.set_xlabel("trial order within fork")
    axes[0][0].set_ylabel("time / condition median")
    fig.suptitle("Drift check (red = rolling median)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_drift_check.png"), dpi=150)
    plt.close(fig)


def main():
    df = load()
    print("Loaded %d measurements from %d fork(s)." % (len(df), df["fork"].nunique()))
    s = five_number(df)
    s.to_csv(os.path.join(OUT, "summary_five_number.csv"), index=False)
    with open(os.path.join(OUT, "summary_tables.md"), "w") as f:
        f.write(markdown_tables(s))
    paired_ratios(df).to_csv(os.path.join(OUT, "paired_ratios.csv"), index=False)
    scaling_slopes(s).to_csv(os.path.join(OUT, "scaling_slopes.csv"), index=False)
    fig_boxplots(df)
    fig_scaling(s)
    fig_ecdf(df)
    fig_drift(df)
    print("Wrote summaries and figures to %s" % OUT)


if __name__ == "__main__":
    main()
