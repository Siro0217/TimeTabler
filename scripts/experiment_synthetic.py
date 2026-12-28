"""N3 & N4: Thực nghiệm trên dữ liệu tổng hợp quy mô cấp trường (368 lớp, 55 phòng, 42 ca)."""
from __future__ import annotations

import json
from pathlib import Path
import random
import statistics
import sys
import time
from typing import Any, Dict, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from timetabler_core import (
    Course,
    Room,
    TimetableInstance,
    check_move_conflict,
    dsatur_coloring,
    find_large_clique,
    local_reschedule,
    simulated_annealing_kempe,
    solve_backtracking,
    welsh_powell_coloring,
)
from timetabler_core.cpsat_reference import solve_with_cpsat
from timetabler_core.local_search import total_soft_penalty


def verify_schedule(
    inst: TimetableInstance, schedule: Dict[str, Tuple[int, str]]
) -> int:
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


def build_synthetic_instance(seed: int = 2026) -> TimetableInstance:
    """Sinh dữ liệu tổng hợp quy mô tương đương bộ VJU (368 lớp, 55 phòng, 42 ca)."""
    rng = random.Random(seed)
    n_courses = 368
    n_rooms = 55
    num_slots = 42
    slots_per_day = 7
    n_lecturers = 120
    n_groups = 60

    # Phân phối sức chứa phòng phủ dải 30..130 (có phòng lớn cho lớp đông)
    rooms: List[Room] = []
    for j in range(n_rooms):
        if j < 10:
            cap = rng.randint(100, 130)
        elif j < 25:
            cap = rng.randint(70, 99)
        elif j < 45:
            cap = rng.randint(45, 69)
        else:
            cap = rng.randint(30, 44)
        rooms.append(Room(id=f"P{j + 1:02d}", capacity=cap))

    max_cap = max(r.capacity for r in rooms)
    courses: List[Course] = []
    for i in range(n_courses):
        lec = f"GV{rng.randrange(n_lecturers) + 1:03d}"
        k_groups = rng.choice([1, 1, 2])
        grps = tuple(sorted(f"N{g + 1:02d}" for g in rng.sample(range(n_groups), k_groups)))
        size = rng.randint(20, min(120, max_cap))
        n_unavail = rng.choice([0, 0, 1, 2])
        unavail = tuple(sorted(rng.sample(range(num_slots), n_unavail))) if n_unavail else ()
        courses.append(
            Course(
                id=f"LHP{i + 1:03d}",
                lecturer=lec,
                size=size,
                groups=grps,
                unavailable_slots=unavail,
            )
        )

    return TimetableInstance(
        courses=courses,
        rooms=rooms,
        num_slots=num_slots,
        slots_per_day=slots_per_day,
    )


def last_period_objective(
    inst: TimetableInstance, schedule: Dict[str, Tuple[int, str]]
) -> int:
    return sum(
        2
        for _, (s, _) in schedule.items()
        if s % inst.slots_per_day == inst.slots_per_day - 1
    )


def main() -> None:
    out_path = Path("results/synthetic_results.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    inst = build_synthetic_instance(seed=2026)
    val_errors = inst.validate()
    edges = sum(len(v) for v in inst.adj.values()) // 2
    max_deg = max(len(v) for v in inst.adj.values())
    clique_lb = len(find_large_clique(inst))
    wp_colors = len(set(welsh_powell_coloring(inst).values()))
    dsat_colors = len(set(dsatur_coloring(inst).values()))

    results: Dict[str, Any] = {
        "seed": 2026,
        "instance": {
            "n_courses": len(inst.courses),
            "n_rooms": len(inst.rooms),
            "num_slots": inst.num_slots,
            "slots_per_day": inst.slots_per_day,
            "n_lecturers": len({c.lecturer for c in inst.courses}),
            "n_groups": len({g for c in inst.courses for g in c.groups}),
            "n_edges": edges,
            "max_degree": max_deg,
            "delta_plus_1": max_deg + 1,
            "log10_search_space": round(inst.search_space_log10(), 2),
            "validation_errors": val_errors,
            "clique_lb": clique_lb,
            "wp_colors": wp_colors,
            "dsatur_colors": dsat_colors,
        },
    }
    print("Instance stats:", results["instance"], flush=True)

    # Backtracking (60s limit)
    t0 = time.perf_counter()
    init = solve_backtracking(inst, time_limit=60.0)
    bt_time = time.perf_counter() - t0
    results["backtracking"] = {
        "feasible": init is not None,
        "time_s": round(bt_time, 4),
        "hard_violations": verify_schedule(inst, init) if init is not None else None,
        "init_soft_penalty": total_soft_penalty(inst, init) if init is not None else None,
        "init_last_period_obj": last_period_objective(inst, init) if init is not None else None,
    }
    print("Backtracking:", results["backtracking"], flush=True)

    # SA across 3 seeds
    if init is not None:
        sa_runs = []
        best_sched = init
        best_pen = total_soft_penalty(inst, init)
        for sd in (42, 123, 2026):
            t1 = time.perf_counter()
            sched, pen = simulated_annealing_kempe(inst, init, max_iter=20000, seed=sd)
            sa_time = time.perf_counter() - t1
            run_info = {
                "seed": sd,
                "penalty": pen,
                "last_period_obj": last_period_objective(inst, sched),
                "time_s": round(sa_time, 4),
                "hard_violations": verify_schedule(inst, sched),
            }
            sa_runs.append(run_info)
            if pen < best_pen:
                best_pen = pen
                best_sched = sched
        pens = [r["penalty"] for r in sa_runs]
        times = [r["time_s"] for r in sa_runs]
        results["simulated_annealing"] = {
            "max_iter": 20000,
            "runs": sa_runs,
            "penalty_mean": round(statistics.mean(pens), 2),
            "penalty_std": round(statistics.stdev(pens), 2),
            "time_mean_s": round(statistics.mean(times), 4),
            "best_last_period_obj": last_period_objective(inst, best_sched),
        }
        print("SA:", results["simulated_annealing"], flush=True)

        # F4: 20 random busy-lecturer events
        rng_ev = random.Random(99)
        events = [
            (inst.course_map[cid].lecturer, s)
            for cid, (s, _) in best_sched.items()
        ]
        chosen = rng_ev.sample(events, min(20, len(events)))
        f4_times: List[float] = []
        f4_changed: List[int] = []
        f4_ok = 0
        for lec, busy_s in chosen:
            t2 = time.perf_counter()
            res = local_reschedule(inst, best_sched, lec, busy_s)
            dt = time.perf_counter() - t2
            f4_times.append(dt)
            if res is not None:
                new_sched, changed = res
                if verify_schedule(inst, new_sched) == 0:
                    f4_ok += 1
                f4_changed.append(len(changed))
        results["reschedule_f4"] = {
            "n_events": len(chosen),
            "n_success": f4_ok,
            "success_rate": round(f4_ok / len(chosen), 4),
            "time_mean_ms": round(statistics.mean(f4_times) * 1000, 4),
            "time_max_ms": round(max(f4_times) * 1000, 4),
            "changed_mean": round(statistics.mean(f4_changed), 2) if f4_changed else 0.0,
            "changed_max": max(f4_changed) if f4_changed else 0,
        }
        print("F4:", results["reschedule_f4"], flush=True)

        # N4: 1000 random check_move_conflict calls
        rng_chk = random.Random(101)
        cids = [c.id for c in inst.courses]
        rids = [r.id for r in inst.rooms]
        chk_times_ms: List[float] = []
        for _ in range(1000):
            cid = rng_chk.choice(cids)
            s = rng_chk.randrange(inst.num_slots)
            rid = rng_chk.choice(rids)
            t3 = time.perf_counter()
            check_move_conflict(inst, best_sched, cid, s, rid)
            chk_times_ms.append((time.perf_counter() - t3) * 1000)
        results["conflict_check_n4"] = {
            "n_checks": 1000,
            "time_mean_ms": round(statistics.mean(chk_times_ms), 6),
            "time_max_ms": round(max(chk_times_ms), 6),
        }
        print("N4:", results["conflict_check_n4"], flush=True)

    # CP-SAT 60s comparison on the same instance (objective = 2 * last-period lectures)
    t4 = time.perf_counter()
    cp_res = solve_with_cpsat(inst, time_limit_sec=60)
    cp_total_s = time.perf_counter() - t4
    results["cpsat"] = {
        "time_limit_sec": 60,
        "status": cp_res["status"],
        "UB": None if cp_res["UB"] == float("inf") else cp_res["UB"],
        "LB": None if cp_res["LB"] == float("inf") else cp_res["LB"],
        "gap": None if cp_res["gap"] == float("inf") else cp_res["gap"],
        "solver_wall_time_s": round(cp_res["wall_time"], 4),
        "total_time_s": round(cp_total_s, 4),
    }
    print("CP-SAT:", results["cpsat"], flush=True)

    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path}", flush=True)


if __name__ == "__main__":
    main()
