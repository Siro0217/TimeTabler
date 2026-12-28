"""N1 & N2 & R8: Chạy thực nghiệm đối chứng trên bộ ITC 2007 Track 3 (comp01-comp21)."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys
import time
from typing import Dict, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from timetabler_core import (
    TimetableInstance,
    dsatur_coloring,
    find_large_clique,
    simulated_annealing_kempe,
    solve_backtracking,
    welsh_powell_coloring,
)
from timetabler_core.cpsat_reference import solve_with_cpsat
from timetabler_core.io_itc2007 import load_itc2007_ctt
from timetabler_core.local_search import total_soft_penalty


def verify_schedule(
    inst: TimetableInstance, schedule: Dict[str, Tuple[int, str]]
) -> int:
    """Đếm tổng số vi phạm ràng buộc cứng của một lịch."""
    violations = 0
    used_sr: Set[Tuple[int, str]] = set()
    counted_pairs: Set[Tuple[str, str]] = set()

    for c in inst.courses:
        if c.id not in schedule:
            violations += 1
            continue
        s, r = schedule[c.id]
        if s < 0 or s >= inst.num_slots or s in c.unavailable_slots:
            violations += 1
        if r not in inst.room_map or c.size > inst.room_map[r].capacity:
            violations += 1
        if (s, r) in used_sr:
            violations += 1
        used_sr.add((s, r))
        for other in inst.adj[c.id]:
            if other in schedule and schedule[other][0] == s:
                pair = (c.id, other) if c.id < other else (other, c.id)
                if pair not in counted_pairs:
                    counted_pairs.add(pair)
                    violations += 1
    return violations


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--time-limit", type=int, default=600)
    parser.add_argument("--bt-limit", type=float, default=60.0)
    parser.add_argument("--max-iter", type=int, default=20000)
    parser.add_argument(
        "--out", type=Path, default=Path("results/itc2007_benchmark.csv")
    )
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    ctt_files = sorted(args.data_dir.glob("comp*.ctt"))
    if not ctt_files:
        print(f"No comp*.ctt files found in {args.data_dir}", file=sys.stderr)
        sys.exit(1)

    header = [
        "instance",
        "n_lectures",
        "n_rooms",
        "n_slots",
        "log10_space",
        "clique_lb",
        "dsatur_colors",
        "wp_colors",
        "bt_feasible",
        "bt_time_s",
        "hard_violations",
        "sa_penalty_init",
        "sa_penalty",
        "sa_time_s",
        "cpsat_status",
        "cpsat_UB",
        "cpsat_LB",
        "cpsat_gap",
        "cpsat_time_s",
    ]

    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        f.flush()
        for path in ctt_files:
            inst = load_itc2007_ctt(path)
            log10_space = round(inst.search_space_log10(), 2)
            clique_lb = len(find_large_clique(inst))
            dsatur_colors = len(set(dsatur_coloring(inst).values()))
            wp_colors = len(set(welsh_powell_coloring(inst).values()))

            t0 = time.perf_counter()
            init = solve_backtracking(inst, time_limit=args.bt_limit)
            bt_time = time.perf_counter() - t0
            bt_feasible = init is not None

            if init is not None:
                sa_pen_init = total_soft_penalty(inst, init)
                t1 = time.perf_counter()
                sa_sched, sa_pen = simulated_annealing_kempe(
                    inst, init, max_iter=args.max_iter, seed=args.seed
                )
                sa_time = time.perf_counter() - t1
                hard_viol = verify_schedule(inst, sa_sched)
            else:
                sa_pen_init = -1
                sa_pen = -1
                sa_time = 0.0
                hard_viol = -1

            cp_res = solve_with_cpsat(inst, time_limit_sec=args.time_limit)
            row = [
                path.stem,
                len(inst.courses),
                len(inst.rooms),
                inst.num_slots,
                log10_space,
                clique_lb,
                dsatur_colors,
                wp_colors,
                int(bt_feasible),
                round(bt_time, 4),
                hard_viol,
                sa_pen_init,
                sa_pen,
                round(sa_time, 4),
                cp_res["status"],
                cp_res["UB"],
                cp_res["LB"],
                cp_res["gap"],
                round(cp_res["wall_time"], 4),
            ]
            writer.writerow(row)
            f.flush()
            print(
                f"{path.stem}: L={len(inst.courses)} w={clique_lb} "
                f"DSAT={dsatur_colors} WP={wp_colors} BT={bt_feasible}({bt_time:.2f}s) "
                f"SA={sa_pen_init}->{sa_pen}({sa_time:.2f}s) "
                f"CP={cp_res['status']} UB={cp_res['UB']} LB={cp_res['LB']}",
                flush=True,
            )


if __name__ == "__main__":
    main()
