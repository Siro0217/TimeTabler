"""N1 & N2 & R8: Chạy thực nghiệm đối chứng trên bộ ITC 2007 Track 3 (comp01-comp21)."""
import argparse
import csv
from pathlib import Path
import time
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from timetabler_core.io_itc2007 import load_itc2007_ctt
from timetabler_core import solve_backtracking, simulated_annealing_kempe
from timetabler_core.cpsat_reference import solve_with_cpsat


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--time-limit", type=int, default=600)
    parser.add_argument("--out", type=Path, default=Path("results/itc2007_benchmark.csv"))
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    ctt_files = sorted(args.data_dir.glob("comp*.ctt"))

    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["instance", "sa_penalty", "sa_time_s", "cpsat_UB", "cpsat_LB", "cpsat_gap", "cpsat_time_s"])
        for path in ctt_files:
            inst = load_itc2007_ctt(path)
            t0 = time.perf_counter()
            init = solve_backtracking(inst, time_limit=60.0)
            if init is not None:
                _, sa_pen = simulated_annealing_kempe(inst, init, max_iter=20000, seed=args.seed)
            else:
                sa_pen = -1
            sa_time = time.perf_counter() - t0

            cp_res = solve_with_cpsat(inst, time_limit_sec=args.time_limit)
            writer.writerow(