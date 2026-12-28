"""Chạy thực nghiệm cho 2 phần mở rộng (Ảnh 5):
1. So sánh cận dưới LP chuẩn (=2), clique ω(G), và Sinh cột / Branch-and-Price.
2. So sánh SA thường vs SA Bền vững & Công bằng giữa các giảng viên.
"""
from __future__ import annotations

import json
from pathlib import Path
import random
import sys
import time
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from timetabler_core import (
    branch_and_price_slots,
    column_generation_lp,
    dsatur_coloring,
    evaluate_robustness_and_fairness,
    find_large_clique,
    local_reschedule,
    simulated_annealing_kempe,
    simulated_annealing_robust_fair,
    solve_backtracking,
)
from timetabler_core.extensions import _capacity_pigeonhole_lb
from timetabler_core.io_itc2007 import load_itc2007_ctt
from experiment_synthetic import build_synthetic_instance


def main() -> None:
    data_dir = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\itc2007")
    out_path = Path("results/extensions_results.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    bounds_summary: List[Dict[str, Any]] = []
    for name in ("comp01", "comp02", "comp05", "comp11", "comp18"):
        ctt_path = data_dir / f"{name}.ctt"
        if not ctt_path.exists():
            continue
        inst = load_itc2007_ctt(ctt_path)
        t0 = time.perf_counter()
        cg = column_generation_lp(inst, max_iters=6, time_limit=1.2)
        clique_lb = len(find_large_clique(inst))
        cap_lb = _capacity_pigeonhole_lb(inst)
        dsat_ub = len(set(dsatur_coloring(inst).values()))
        lp_assign = 2.0 if any(inst.adj.values()) else 1.0
        eff_lb = float(cg["lp_value"])
        entry = {
            "instance": name,
            "n_lectures": len(inst.courses),
            "n_rooms": len(inst.rooms),
            "num_slots": inst.num_slots,
            "lp_assign_bound": lp_assign,
            "clique_bound": clique_lb,
            "capacity_lb": cap_lb,
            "cg_lp_bound": eff_lb,
            "raw_cg_lp": cg["raw_cg_lp"],
            "certified_lp": cg["certified_lp"],
            "dsatur_ub": dsat_ub,
            "num_columns": cg["num_columns"],
            "certifies_infeasible": eff_lb > inst.num_slots + 1e-6,
            "elapsed_s": round(time.perf_counter() - t0, 4),
        }
        bounds_summary.append(entry)
        print(
            f"[Bounds] {name}: LP_assign={lp_assign} w={clique_lb} cap={cap_lb} "
            f"LB_ext={eff_lb} (raw={cg['raw_cg_lp']}, cert={cg['certified_lp']}) "
            f"UB={dsat_ub} cols={cg['num_columns']} ({entry['elapsed_s']}s)",
            flush=True,
        )

    # Bộ tổng hợp 368 lớp
    synth = build_synthetic_instance(seed=2026)
    t0 = time.perf_counter()
    cg_s = column_generation_lp(synth, max_iters=4, time_limit=1.2)
    w_s = len(find_large_clique(synth))
    cap_s = _capacity_pigeonhole_lb(synth)
    u_s = len(set(dsatur_coloring(synth).values()))
    bounds_summary.append(
        {
            "instance": "synthetic_368",
            "n_lectures": len(synth.courses),
            "n_rooms": len(synth.rooms),
            "num_slots": synth.num_slots,
            "lp_assign_bound": 2.0,
            "clique_bound": w_s,
            "capacity_lb": cap_s,
            "cg_lp_bound": float(cg_s["lp_value"]),
            "raw_cg_lp": cg_s["raw_cg_lp"],
            "certified_lp": cg_s["certified_lp"],
            "dsatur_ub": u_s,
            "num_columns": cg_s["num_columns"],
            "certifies_infeasible": float(cg_s["lp_value"]) > synth.num_slots + 1e-6,
            "elapsed_s": round(time.perf_counter() - t0, 4),
        }
    )
    print(f"[Bounds] synthetic_368: LP_assign=2.0 w={w_s} cap={cap_s} LB_ext={cg_s['lp_value']} cols={cg_s['num_columns']}", flush=True)

    # So sánh SA thường vs SA Bền vững & Công bằng trên comp02, comp03, synthetic_368
    rf_results: List[Dict[str, Any]] = []
    targets = [
        ("comp02", load_itc2007_ctt(data_dir / "comp02.ctt")),
        ("comp03", load_itc2007_ctt(data_dir / "comp03.ctt")),
        ("synthetic_368", synth),
    ]
    for label, inst in targets:
        init = solve_backtracking(inst, time_limit=15.0)
        if init is None:
            continue
        t0 = time.perf_counter()
        sa_sched, _ = simulated_annealing_kempe(inst, init, max_iter=2000, seed=42)
        t_sa = round(time.perf_counter() - t0, 4)
        m_sa = evaluate_robustness_and_fairness(inst, sa_sched)

        t1 = time.perf_counter()
        rf_sched, m_rf = simulated_annealing_robust_fair(inst, init, max_iter=2000, seed=42)
        t_rf = round(time.perf_counter() - t1, 4)

        # Kiểm chứng cải tiến F4 giữ phòng (đếm số lớp đổi trung bình trên 20 sự kiện báo bận)
        rng = random.Random(99)
        events = [(inst.course_map[cid].lecturer, s) for cid, (s, _) in rf_sched.items()]
        chosen = rng.sample(events, min(20, len(events)))
        changed_counts = []
        f4_ok = 0
        f4_times = []
        for lec, bs in chosen:
            ts = time.perf_counter()
            res = local_reschedule(inst, rf_sched, lec, bs)
            f4_times.append((time.perf_counter() - ts) * 1000.0)
            if res is not None:
                f4_ok += 1
                changed_counts.append(len(res[1]))

        row = {
            "instance": label,
            "sa_standard": {**m_sa, "time_s": t_sa},
            "sa_robust_fair": {**m_rf, "time_s": t_rf},
            "f4_improved": {
                "n_events": len(chosen),
                "n_success": f4_ok,
                "changed_mean": round(sum(changed_counts) / max(1, len(changed_counts)), 2),
                "changed_max": max(changed_counts) if changed_counts else 0,
                "time_mean_ms": round(sum(f4_times) / max(1, len(f4_times)), 4),
            },
        }
        rf_results.append(row)
        print(
            f"[RobustFair] {label}: SA(pen={m_sa['total_soft_penalty']}, max={m_sa['max_lecturer_penalty']}, E={m_sa['expected_disruption']}, jain={m_sa['jain_fairness']}) "
            f"vs RF(pen={m_rf['total_soft_penalty']}, max={m_rf['max_lecturer_penalty']}, E={m_rf['expected_disruption']}, jain={m_rf['jain_fairness']}) "
            f"| F4 changed_mean={row['f4_improved']['changed_mean']}",
            flush=True,
        )

    out_path.write_text(
        json.dumps({"bounds": bounds_summary, "robust_fair": rf_results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Saved {out_path}", flush=True)


if __name__ == "__main__":
    main()
