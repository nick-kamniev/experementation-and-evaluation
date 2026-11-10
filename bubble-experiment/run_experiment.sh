#!/usr/bin/env bash
# Runs the full experiment: compiles the code, records the environment, and
# executes FORKS independent JVM runs (each writes results/raw/fork_<n>.csv).
#
# Usage:  ./run_experiment.sh              # full experiment (5 forks x 10 reps)
#         FORKS=2 REPS=3 SIZES=100,500 WARMUP=3 ./run_experiment.sh   # quick smoke test
set -euo pipefail
cd "$(dirname "$0")"

FORKS="${FORKS:-5}"
REPS="${REPS:-10}"          # repetitions per fork -> FORKS*REPS observations per cell
SIZES="${SIZES:-100,500,1000,5000,10000}"
WARMUP="${WARMUP:-20}"
OUT="results/raw"

# Fixed JVM settings = control variables: serial GC (no background GC threads),
# fixed heap size (no resizing during the measurement).
JVM_FLAGS="-XX:+UseSerialGC -Xms512m -Xmx512m"

rm -rf build && mkdir -p build "$OUT"
javac -d build src/exp01/*.java

# Record the environment so the Apparatus section can be filled in accurately.
{
  echo "date: $(date -Iseconds)"
  echo "--- java -version"; java -version 2>&1
  echo "--- uname -a"; uname -a
  echo "--- /etc/os-release"; cat /etc/os-release 2>/dev/null || true
  echo "--- lscpu"; lscpu 2>/dev/null || true
  echo "--- free -h"; free -h 2>/dev/null || true
  echo "--- cpu governor"; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo "n/a"
  echo "--- jvm flags: $JVM_FLAGS"
  echo "--- parameters: FORKS=$FORKS REPS=$REPS SIZES=$SIZES WARMUP=$WARMUP"
} > results/environment.txt

for ((f = 0; f < FORKS; f++)); do
  java $JVM_FLAGS -cp build exp01.Benchmark "$f" "$REPS" "$OUT/fork_${f}.csv" "$SIZES" "$WARMUP"
done

echo "All forks finished. Now run:  python3 analysis/analyze.py"
