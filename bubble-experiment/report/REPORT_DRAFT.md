# Which Bubble Sort Variant Should Bubble Inc. Ship? A Running-Time Experiment

*Experiment 1, Experimentation & Evaluation 2026*
*Author: Mykyta Kamniev — GitHub repository: TODO (paste URL)*

> **How to use this draft:** copy the text of each section into your copy of the Google Doc template.
> Everything marked **TODO** needs your input (machine details, results, interpretation).
> Sections 1, 2.1–2.4 are ready to paste once you check them against what you actually did.

---

## Abstract  *(write last, 120–130 words)*

TODO – after the analysis. Suggested skeleton: (1) one sentence on the problem (choosing a sorting
algorithm for a Java library), (2) what you did (3 algorithms × 5 input types × 5 sizes, 50 repetitions
each, JIT warm-up, randomised order), (3) main finding (which algorithm is fastest, by how much, in which
situations), (4) one-sentence recommendation.

---

## 1. Introduction

Sorting is among the most frequently used operations in application code, so the sorting routine shipped in
a general-purpose utility library is called on very different data: short and long arrays, random data,
data that is already (almost) ordered, data with many duplicates. Bubble Inc. has three candidate
implementations of bubble sort, which differ only in *when they stop*:

* `BubbleSortPassPerItem` always performs *n* full passes over the array.
* `BubbleSortUntilNoChange` repeats full passes until a pass makes no swap.
* `BubbleSortWhileNeeded` shrinks the range of each pass to the position of the last swap of the previous pass.

All three are correct, so the decision hinges on execution time (lower is better). Counting comparisons
suggests clear differences, e.g. on already-sorted input `PassPerItem` does ~*n*² comparisons while the other
two do ~*n*, but real running time on the JVM also depends on branch prediction, memory access and JIT
compilation, so theory alone is not a safe basis for a product decision. Moreover, measuring Java execution
time is error-prone (JIT warm-up, garbage collection, timer resolution, order effects).

This report describes a controlled experiment that measures the sorting time of the three algorithms
for five input types and five array sizes, with measures to make the timings reliable (warm-up, fresh and
identical inputs, randomised trial order, repeated JVM forks), and gives an evidence-based recommendation.

### Hypotheses *(must be finalised BEFORE you run the full experiment)*

Reasoning behind the predictions: `PassPerItem` always does *n*(*n*−1) comparisons; `WhileNeeded` does at
most *n*(*n*−1)/2 because it shortens every pass; `UntilNoChange` stops after the first swap-free pass.
The number of swaps is identical for all three (it is fixed by the input), so on data that needs many
swaps the saving in comparisons can reduce total time by *less* than half.

Unless stated otherwise, "median" is the median of the 50 sorting times (dependent variable) of one
condition (algorithm × input type × size), and "ratio" is the median of the paired per-repetition time ratios
(all algorithms sort identical data in a repetition).

* **H1 (random input):** For random arrays with *n* ≥ 1000, `WhileNeeded` has a median sorting time at least
  10 % lower than both `UntilNoChange` and `PassPerItem`. *(Independent variables: algorithm, size;
  input type fixed to random.)*
* **H2 (sorted input):** For sorted arrays with *n* = 10 000, the median sorting time of `PassPerItem` is at
  least 100× that of `UntilNoChange` and at least 100× that of `WhileNeeded`. *(Theory predicts roughly
  *n*/2 ≈ 5000×, so 100× is a deliberately safe threshold.)*
* **H3 (reversed input):** For reversed arrays, the log–log slope of median time against *n* (sizes ≥ 500) is
  between 1.8 and 2.2 for all three algorithms, i.e. quadratic growth.
* **H4 (reversed input, ranking):** For reversed arrays with *n* ≥ 1000, `WhileNeeded` has the lowest median
  sorting time of the three algorithms.
* **H5 (early exit):** For random arrays with *n* ≥ 1000, `UntilNoChange` is not slower than `PassPerItem`
  (ratio ≤ 1.1), because it never does more comparisons than `PassPerItem`.
* **H6 (overall):** At *n* = 10 000, `WhileNeeded` has the lowest median sorting time on random, reversed,
  nearly sorted and few-unique input, and on sorted input its median is within 20 % of `UntilNoChange`.

**Decision rule:** a hypothesis is *supported* only if the stated condition holds at every size it covers;
if it fails at any covered size, it is reported as *not supported* (and the sizes where it holds are noted
in the Discussion).

*(These are your hypotheses to own: change thresholds if you disagree, but do it before the full run.)*

---

## 2. Method

### 2.1 Variables

| Independent variable | Levels |
|---|---|
| Sorting algorithm | `BubbleSortUntilNoChange`, `BubbleSortWhileNeeded`, `BubbleSortPassPerItem` |
| Input type | random; sorted (ascending); reversed (descending); nearly sorted (ascending + n/20 random swaps); few unique (random values from only 10 distinct values) |
| Array size *n* | 100, 500, 1000, 5000, 10 000 |

| Dependent variable | Measurement | Scale |
|---|---|---|
| Sorting time | Elapsed time of one call `sorter.sort(array)` measured with `System.nanoTime()`, reported in ms | Ratio (continuous) |

| Control variable | Fixed value |
|---|---|
| Element type | `Integer[]` (boxed, so values are compared via `compareTo`) |
| Data given to the algorithms | Identical for all three algorithms within a repetition (same seeded generator) |
| JVM garbage collector / heap | Serial GC, `-Xms512m -Xmx512m` |
| JIT state | Warm-up of 20 iterations × all algorithms × all input types × sizes {1000, 5000} before measuring |
| Machine state | Power plugged in, no other applications running, same machine for all runs — **TODO confirm** |

### 2.2 Design

Type of study: **☒ Experiment** (☐ Observational ☐ Quasi-experiment) — we manipulate the independent variables
and assign conditions ourselves, in random order.
Number of factors: **☒ Multi-factor design** (three factors).

Explanation (use course terminology): a **3 × 5 × 5 fully crossed (factorial) within-subjects /
repeated-measures design**. Every "unit" (a generated input array, identified by input type, size, repetition)
is sorted by all three algorithms, so the algorithm factor is *within* the unit and comparisons are paired.
Input type and size are crossed with it, giving 75 conditions with 50 repetitions each
(5 forks × 10 repetitions). The order of all trials within a fork is randomised (randomisation / counterbalancing
to prevent order effects); the fixed seeds keep the data reproducible.

**Figure (design table, as in Field & Hole, Ch. 3):** TODO – draw a table with the 3 algorithms as columns and
rows for input type × size, each cell annotated "50 measurements", or reuse this layout:

```
                         Algorithm
 Input type   Size   UntilNoChange   WhileNeeded   PassPerItem
 RANDOM        100       50              50            50
               ...
              10000      50              50            50
 SORTED        ...
 REVERSED      ...
 NEARLY_SORTED ...
 FEW_UNIQUE    ...
```

### 2.3 Apparatus and Materials

* **Hardware:** TODO – CPU model, cores, RAM (see `results/environment.txt`, produced by the run script).
* **OS:** TODO – e.g. Ubuntu xx.xx (see `results/environment.txt`).
* **Software:** TODO – exact `java -version` output (e.g. OpenJDK 21), Python 3.x with pandas/numpy/matplotlib
  versions for the analysis.
* **Code:** `src/exp01/Benchmark.java` (hand-written harness, no JMH), `run_experiment.sh`,
  `analysis/analyze.py`; repository URL: TODO.
* **Measurement:** `System.nanoTime()` immediately before and after the `sort` call (monotonic,
  sub-microsecond resolution); input generation, GC and correctness verification happen outside the timed region.
  Results are stored as CSV (one row per trial).

### 2.4 Procedure

1. `run_experiment.sh` compiles the code, records the environment and starts 5 independent JVM forks one after another.
2. In each fork: (a) **warm-up** — 20 iterations of every algorithm on every input type for *n* = 1000 and 5000 (results discarded);
   (b) a schedule of all 3 × 5 × 5 × 10 = 750 trials is built and **shuffled** with a fixed seed;
   (c) for each trial: generate the input array from a deterministic seed, call `System.gc()`, read `nanoTime()`,
   call `sort`, read `nanoTime()`, verify that the output is sorted, append the row to the CSV.
3. After all forks finished, `analyze.py` computes the five-number summaries, paired ratios, log–log slopes and figures.
4. Total duration: TODO (minutes). The machine was left idle during the run — **TODO confirm**.

---

## 3. Results

### 3.1 Visual Overview

Insert (all generated by `analysis/analyze.py` into `results/`):

* `fig_boxplots.png` — box plots of sorting time for every algorithm × input type × size (log scale).
* `fig_scaling.png` — median time vs. *n* (log–log), showing growth rate.
* `fig_ecdf.png` — empirical CDFs at *n* = 10 000.
* `fig_drift_check.png` — time relative to condition median vs. trial order (shows warm-up/drift is absent) — optional, good for threats to validity.

Write 2–4 sentences describing *what the figures show* without interpreting (e.g. "In the sorted panel, the PassPerItem boxes lie roughly two orders of magnitude above…").

### 3.2 Descriptive Statistics

Paste the tables from `results/summary_tables.md` (min, Q1, median, Q3, max per condition, in ms; *N* = 50 each).
If the full 75-row set is too long for the main text, show *n* = 1000 and *n* = 10 000 there and the rest in the Appendix.

Explain "in plain English": the median is the typical time (half of runs faster, half slower); Q1–Q3 is the
range of the middle half of runs, so a narrow box means stable timings; min/max show best and worst runs,
and a max far above Q3 indicates occasional slow outliers (e.g. GC or OS interference).
Optionally also report `paired_ratios.csv` (median of the per-repetition time ratio to `WhileNeeded`)
and `scaling_slopes.csv` (empirical exponent; ≈ 2 means quadratic, ≈ 1 linear).

---

## 4. Discussion

### 4.1 Compare Hypothesis to Results
TODO – for each of H1–H6: restate the result with numbers from the tables, say supported / not supported,
and if not supported, speculate why (e.g. constant factors, branch prediction, the extra `changed = true`
store, JIT optimisation differences).

### 4.2 Limitations and Threats to Validity
Points to consider and tailor to your final results:

* **Single machine / JVM:** results may not generalise to other hardware, JVM versions or JIT settings.
* **Integer arrays only:** boxed `Integer` and its `compareTo`; other element types or expensive comparisons
  would shift the balance toward the algorithm with the fewest comparisons.
* **Input types are synthetic:** real-world data may differ; "nearly sorted" is defined by random swaps only.
* **JIT/GC:** warm-up reduces but cannot guarantee a steady state; `System.gc()` before each trial may alter cache state; a fixed serial GC differs from default settings.
* **OS noise / frequency scaling:** background processes and CPU turbo/thermal behaviour were not fully controlled.
* **Limited sizes:** n ≤ 10 000; bubble sort is quadratic, so larger inputs were impractical.
* **Remedies:** repeat on multiple machines, use JMH, add more element types and real datasets, pin the CPU frequency.

### 4.3 Conclusions
TODO – 3–5 sentences ending with the **explicit recommendation** to Bubble Inc. (which class to ship and
under what conditions, e.g. "ship `BubbleSortWhileNeeded`, since it was fastest or tied in all input types").

---

## Appendix

### A. Materials
Not applicable (no participants, no consent forms).

### B. Reproduction Package
GitHub repository: TODO URL. Contains all source code, raw data (`results/raw/fork_*.csv`),
`results/environment.txt`, and the analysis script. Reproduce with `./run_experiment.sh` and
`python3 analysis/analyze.py` (see README).
