
---

## Abstract (127 words)

Bubble Inc. must choose one of three bubble-sort variants for its Java library, based on execution time. We measured the sorting time of BubbleSortUntilNoChange, BubbleSortWhileNeeded and BubbleSortPassPerItem on five input types (random, sorted, reversed, nearly sorted, few unique values) and five array sizes (100 to 10,000), with 50 measurements per condition. We used JIT warm-up, identical seeded inputs for all algorithms, randomised trial order and five separate JVM runs. BubbleSortWhileNeeded had the lowest median time in all 25 conditions: about 25-29% faster than PassPerItem and about half the time of UntilNoChange on random data (n of 1000 or more), and thousands of times faster than PassPerItem on sorted data. Time grew quadratically with size, except on sorted input for the two early-exiting variants. We recommend shipping BubbleSortWhileNeeded.

---

## 3.1 Visual Overview (text to go with your figures)

*(Insert `fig_boxplots.png`, `fig_scaling.png`, `fig_ecdf.png`; optionally `fig_drift_check.png`. TODO: look at the figures and adjust this text to what you actually see.)*

In the box plots the three algorithms form clearly separated groups for random, reversed, nearly sorted and few-unique input, with the boxes of one algorithm rarely overlapping those of another at the same size. On sorted input the `UntilNoChange` and `WhileNeeded` boxes lie close together and several orders of magnitude below `PassPerItem`. On the log–log scaling plot the curves of all conditions are roughly straight lines with similar slopes, except the two early-exit algorithms on sorted input, which are much flatter.

## 3.2 Descriptive Statistics

*(Paste the five tables from `summary_tables.md`; they already show min, Q1, median, Q3, max, N = 50.)*

How to read them: the **median** is the typical sorting time (half of the 50 runs were faster, half slower); **Q1–Q3** is the range of the middle half of the runs, so a narrow range means stable timings; **min** and **max** are the fastest and slowest runs. For example, for random arrays with n = 10 000, `WhileNeeded` had a median of 194.2 ms (middle half 189.8–195.1 ms), `PassPerItem` 273 ms (270.8–294.9 ms) and `UntilNoChange` 420.2 ms (415–425.6 ms). A few conditions have a maximum far above Q3 (e.g. `UntilNoChange`, random, n = 1000: median 4.019 ms, max 10.44 ms), i.e. occasional slow runs.

Paired ratios (time of the algorithm divided by the time of `WhileNeeded` on the *same* array; median over 50 repetitions) at n = 10 000:

| Input type | PassPerItem / WhileNeeded | UntilNoChange / WhileNeeded |
|---|---|---|
| Random | 1.42 | 2.18 |
| Sorted | 6665 | 1.24 |
| Reversed | 1.37 | 2.01 |
| Nearly sorted | 1.61 | 2.45 |
| Few unique | 1.18 | 1.60 |

Log–log slopes of median time vs. n (sizes 500–10 000): about 2.0 for all three algorithms on random, reversed and nearly sorted input (1.87–1.94 on few-unique); on sorted input 0.66 (`UntilNoChange`), 0.62 (`WhileNeeded`) and 2.04 (`PassPerItem`). A slope of 1 means time doubles when n doubles, a slope of 2 means it quadruples.

---

## 4.1 Compare Hypotheses to Results

| Hyp. | Verdict | Evidence |
|---|---|---|
| H1 | **Supported** | Random, n = 1000 / 5000 / 10 000: `WhileNeeded` median 1.94 / 47.3 / 194.2 ms vs. `PassPerItem` 2.59 / 64.6 / 273 ms (25 %, 27 %, 29 % lower) and `UntilNoChange` 4.02 / 102 / 420 ms (52 %, 54 %, 54 % lower). All exceed the 10 % threshold. |
| H2 | **Supported** | Sorted, n = 10 000: `PassPerItem` 206.9 ms vs. 0.0384 ms (`UntilNoChange`, ≈ 5400×) and 0.0312 ms (`WhileNeeded`, ≈ 6600×); the paired ratio to `WhileNeeded` is 6665. Far above 100×. |
| H3 | **Supported** | Reversed: slopes 2.01 (`UntilNoChange`), 2.01 (`WhileNeeded`), 2.02 (`PassPerItem`), all within 1.8–2.2. |
| H4 | **Supported** | Reversed, n = 1000 / 5000 / 10 000: `WhileNeeded` 2.04 / 52.8 / 211 ms is lowest vs. `PassPerItem` 2.75 / 73.0 / 290 ms and `UntilNoChange` 4.09 / 107 / 428 ms. |
| H5 | **Not supported** | Random, n ≥ 1000: `UntilNoChange` is *slower* than `PassPerItem`: 4.02 vs. 2.59 ms (n = 1000), 102 vs. 64.6 ms (5000), 420 vs. 273 ms (10 000), i.e. a ratio of about 1.55, far above the 1.1 limit. |
| H6 | **Supported, but borderline on one clause** | At n = 10 000 `WhileNeeded` has the lowest median on random (194.2 vs. 273 / 420.2), reversed (211.3 vs. 290.4 / 427.7), nearly sorted (141.8 vs. 225.1 / 341) and few-unique input (246.5 vs. 290.2 / 395.9). On sorted input its median (0.0312 ms) is 18.8 % below that of `UntilNoChange` (0.0384 ms), i.e. within 20 % *of UntilNoChange*; however the paired ratio is 1.24, which means `UntilNoChange` takes 24 % longer than `WhileNeeded`. By the wording of H6 it is supported, but say openly that it depends on which time is used as the reference. The absolute difference is only about 7 µs. |

**Why H5 failed (speculation, not tested).** The result is not explained by the number of comparisons: on reversed input both `PassPerItem` and `UntilNoChange` perform exactly n passes, yet `UntilNoChange` is about 1.5× slower there too (e.g. 428 vs. 290 ms at n = 10 000). So the gap comes from the cost per operation, not from the algorithm doing more work. Possible causes are the extra `changed = true` write in the swap path and different JIT optimisation of the `do … while (changed)` loop compared with the simple counted loops of `PassPerItem`. Confirming this would require looking at the compiled code or benchmarking modified variants.

Other observations worth a sentence: (a) on nearly sorted input the early-exit variants do not help much, because slopes are still about 2: bubble sort moves a too-large element right quickly, but moves a too-small element left only one position per pass, so a few displaced elements still require many passes. (b) The few-unique advantage of `WhileNeeded` over `PassPerItem` is small and not monotonic in n (1.08–1.24), which we cannot explain. (c) The sorted slopes of about 0.6 (< 1) probably reflect fixed overhead (call, timer) dominating at these microsecond times.

## 4.2 Limitations and Threats to Validity (tailored)

* **One machine / one JVM:** TODO name your CPU, OS, Java version (see `results/environment.txt`). Constant factors such as the H5 effect may differ on other hardware or JVM versions.
* **Only boxed `Integer`, cheap comparisons:** the relative ranking could change for types with expensive `compareTo`, where fewer comparisons matter more.
* **Synthetic inputs:** the five input types are artificial; "nearly sorted" is defined by random swaps only and turned out to be hard for bubble sort.
* **Timing at the microsecond scale (sorted input):** at these durations `nanoTime()` overhead and OS noise are a visible fraction of the measurement, and some quartiles suggest two clusters of values (e.g. sorted, n = 100: Q1 0.0023 ms vs. median 0.0039 ms). The conclusions for sorted input rest mainly on the huge `PassPerItem` gap and are insensitive to this.
* **Outliers:** occasional slow runs (e.g. max 10.44 ms vs. median 4.02 ms) indicate background interference; we report medians and quartiles, which are robust to them.
* **Residual JIT/GC effects:** warm-up and `System.gc()` before each trial reduce but cannot eliminate them; fixed serial GC differs from default JVM settings. fig_drift_check.png showed a slight drift.
* **Limited size range (n ≤ 10 000)** and no stress on cache effects for much larger arrays.
* **Remedies:** repeat on several machines, use JMH, test more element types, real data sets and larger n, and inspect JIT output to explain the H5 result.

## 4.3 Conclusions

On all 25 conditions (5 input types × 5 sizes) `BubbleSortWhileNeeded` had the lowest median sorting time. At n = 10 000 it was 15–38 % faster than `PassPerItem` on random, reversed, nearly sorted and few-unique input, and 1.2–2.5× faster than `UntilNoChange` (on sorted input only the `PassPerItem` gap is large). `PassPerItem` is dramatically worse on sorted input (about 6600× slower at n = 10 000) because it never stops early. Contrary to our prediction, `UntilNoChange` was slower than `PassPerItem` on random data, which shows that fewer comparisons in theory do not guarantee a faster implementation on the JVM. **Recommendation: Bubble Inc. should include `BubbleSortWhileNeeded`.** If a sorting algorithm for general use is the goal, note that all three are quadratic; this experiment only ranks the bubble-sort variants.
