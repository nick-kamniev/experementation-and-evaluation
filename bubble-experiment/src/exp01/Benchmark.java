package exp01;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/**
 * Benchmark harness for the Bubble Inc. sorting-algorithm experiment.
 *
 * <p>One invocation of {@code main} is one <em>fork</em>, i.e. one fresh JVM. It
 * (1) warms up the JIT compiler, (2) executes a randomly ordered schedule of
 * measured trials, and (3) writes one CSV row per trial.
 *
 * <p>Design decisions that make the timings more reliable:
 * <ul>
 *   <li><b>Warm-up:</b> all algorithms are run on all input types before measuring,
 *       so the JIT has (mostly) finished compiling when the stopwatch starts.</li>
 *   <li><b>Fresh input per trial:</b> every trial sorts its own freshly generated
 *       array (an in-place sort would otherwise be handed already sorted data).</li>
 *   <li><b>Paired inputs:</b> the three algorithms get <em>identical</em> data for the
 *       same (input type, size, repetition) because the data is generated from a
 *       deterministic seed.</li>
 *   <li><b>Randomised trial order:</b> the full schedule is shuffled, so slow drift
 *       (thermal throttling, background load, JIT state) is spread over all
 *       conditions instead of favouring whichever algorithm happens to run last.</li>
 *   <li><b>Timing only the sort call:</b> input generation, GC and the correctness
 *       check happen outside the timed region. {@link System#nanoTime()} is used
 *       because it is monotonic and has sub-microsecond resolution.</li>
 *   <li><b>GC before each trial</b> (outside the timed region) so that a collection
 *       is unlikely to be triggered by leftovers from earlier trials.</li>
 *   <li><b>Correctness check:</b> after timing, each result is verified to be
 *       sorted; a broken sorter aborts the run instead of producing bogus timings.</li>
 * </ul>
 *
 * <p>Usage: {@code java exp01.Benchmark <fork> <repsPerFork> <outCsv> [sizes] [warmupIters]}
 * where {@code sizes} is a comma-separated list such as {@code 100,1000}.
 */
public final class Benchmark {

	/** The input-data types (independent variable). */
	enum InputType {
		/** Uniformly random integers. */
		RANDOM,
		/** Already in ascending order. */
		SORTED,
		/** Strictly descending order (worst case for bubble sort). */
		REVERSED,
		/** Ascending order followed by n/20 random swaps of two positions. */
		NEARLY_SORTED,
		/** Random values drawn from only 10 distinct values. */
		FEW_UNIQUE
	}

	/** One measured run: which algorithm sorts which data. */
	private static final class Trial {
		final String algorithm;
		final InputType type;
		final int size;
		final int rep; // global repetition index (unique across forks)

		Trial(String algorithm, InputType type, int size, int rep) {
			this.algorithm = algorithm;
			this.type = type;
			this.size = size;
			this.rep = rep;
		}
	}

	private static final int[] DEFAULT_SIZES = { 100, 500, 1000, 5000, 10000 };
	private static final int DEFAULT_WARMUP_ITERS = 20;
	private static final int[] WARMUP_SIZES = { 1000, 5000 };
	private static final long BASE_SEED = 20260;
	/** Offset so that all values are heap-allocated Integers (outside the Integer cache). */
	private static final int OFFSET = 1000;

	/** Written after every trial so the JIT cannot discard the sorting work. */
	private static volatile int sink;

	public static void main(String[] args) throws IOException {
		if (args.length < 3) {
			System.err.println("Usage: java exp01.Benchmark <fork> <repsPerFork> <outCsv> [sizes] [warmupIters]");
			System.exit(2);
		}
		final int fork = Integer.parseInt(args[0]);
		final int repsPerFork = Integer.parseInt(args[1]);
		final Path out = Paths.get(args[2]);
		final int[] sizes = args.length > 3 ? parseSizes(args[3]) : DEFAULT_SIZES;
		final int warmupIters = args.length > 4 ? Integer.parseInt(args[4]) : DEFAULT_WARMUP_ITERS;

		final Map<String, Sorter<Integer>> algorithms = algorithms();

		System.err.printf("[fork %d] warming up (%d iterations)...%n", fork, warmupIters);
		warmUp(algorithms, warmupIters);

		final List<Trial> schedule = buildSchedule(algorithms, sizes, fork, repsPerFork);
		System.err.printf("[fork %d] running %d trials%n", fork, schedule.size());

		if (out.getParent() != null) {
			Files.createDirectories(out.getParent());
		}
		try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(out, StandardCharsets.UTF_8))) {
			w.println("fork,trial_index,algorithm,input_type,size,rep,time_ns");
			int index = 0;
			for (Trial t : schedule) {
				final long ns = runTrial(algorithms.get(t.algorithm), t, true);
				w.printf("%d,%d,%s,%s,%d,%d,%d%n", fork, index, t.algorithm, t.type, t.size, t.rep, ns);
				index++;
				if (index % 100 == 0) {
					System.err.printf("[fork %d] %d/%d%n", fork, index, schedule.size());
				}
			}
		}
		System.err.printf("[fork %d] done -> %s%n", fork, out);
	}

	/** The three candidate algorithms, keyed by class name. */
	private static Map<String, Sorter<Integer>> algorithms() {
		final Map<String, Sorter<Integer>> m = new LinkedHashMap<>();
		m.put("BubbleSortUntilNoChange", new BubbleSortUntilNoChange<Integer>());
		m.put("BubbleSortWhileNeeded", new BubbleSortWhileNeeded<Integer>());
		m.put("BubbleSortPassPerItem", new BubbleSortPassPerItem<Integer>());
		return m;
	}

	/** Runs every algorithm on every input type for several iterations; results are discarded. */
	private static void warmUp(Map<String, Sorter<Integer>> algorithms, int iterations) {
		for (int it = 0; it < iterations; it++) {
			for (int size : WARMUP_SIZES) {
				for (InputType type : InputType.values()) {
					for (Map.Entry<String, Sorter<Integer>> e : algorithms.entrySet()) {
						runTrial(e.getValue(), new Trial(e.getKey(), type, size, -1 - it), false);
					}
				}
			}
		}
	}

	/** Builds the full (algorithm x type x size x rep) schedule and shuffles it reproducibly. */
	private static List<Trial> buildSchedule(Map<String, Sorter<Integer>> algorithms, int[] sizes, int fork,
			int repsPerFork) {
		final List<Trial> schedule = new ArrayList<>();
		for (int r = 0; r < repsPerFork; r++) {
			final int globalRep = fork * repsPerFork + r;
			for (int size : sizes) {
				for (InputType type : InputType.values()) {
					for (String alg : algorithms.keySet()) {
						schedule.add(new Trial(alg, type, size, globalRep));
					}
				}
			}
		}
		Collections.shuffle(schedule, new Random(BASE_SEED + fork));
		return schedule;
	}

	/**
	 * Executes one trial. Only the call to {@code sorter.sort} lies between the two
	 * {@code nanoTime()} calls.
	 *
	 * @return the elapsed time in nanoseconds
	 */
	private static long runTrial(Sorter<Integer> sorter, Trial t, boolean gcFirst) {
		final Integer[] data = generate(t.type, t.size, seedFor(t));
		if (gcFirst) {
			System.gc();
		}
		final long start = System.nanoTime();
		sorter.sort(data);
		final long end = System.nanoTime();

		assertSorted(data, t);
		sink += data[data.length / 2];
		return end - start;
	}

	/** Deterministic seed: the same (type, size, rep) always yields the same data. */
	private static long seedFor(Trial t) {
		return BASE_SEED + 1_000_003L * t.type.ordinal() + 10_007L * t.size + 31L * t.rep;
	}

	/** Generates the input array for the given type, size and seed. */
	static Integer[] generate(InputType type, int n, long seed) {
		final Random rnd = new Random(seed);
		final Integer[] a = new Integer[n];
		switch (type) {
		case RANDOM:
			for (int i = 0; i < n; i++) {
				a[i] = rnd.nextInt();
			}
			break;
		case SORTED:
			for (int i = 0; i < n; i++) {
				a[i] = OFFSET + i;
			}
			break;
		case REVERSED:
			for (int i = 0; i < n; i++) {
				a[i] = OFFSET + (n - i);
			}
			break;
		case NEARLY_SORTED:
			for (int i = 0; i < n; i++) {
				a[i] = OFFSET + i;
			}
			for (int k = 0; k < n / 20; k++) {
				final int i = rnd.nextInt(n);
				final int j = rnd.nextInt(n);
				final Integer tmp = a[i];
				a[i] = a[j];
				a[j] = tmp;
			}
			break;
		case FEW_UNIQUE:
			for (int i = 0; i < n; i++) {
				a[i] = OFFSET + rnd.nextInt(10);
			}
			break;
		default:
			throw new IllegalArgumentException("Unknown input type: " + type);
		}
		return a;
	}

	private static void assertSorted(Integer[] a, Trial t) {
		for (int i = 1; i < a.length; i++) {
			if (a[i - 1] > a[i]) {
				throw new IllegalStateException(
						t.algorithm + " produced unsorted output for " + t.type + ", n=" + t.size);
			}
		}
	}

	private static int[] parseSizes(String csv) {
		final String[] parts = csv.split(",");
		final int[] s = new int[parts.length];
		for (int i = 0; i < parts.length; i++) {
			s[i] = Integer.parseInt(parts[i].trim());
		}
		return s;
	}
}
