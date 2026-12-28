from __future__ import annotations
from collections import defaultdict
from typing import Any, Dict, List
from ortools.sat.python import cp_model
from .models import TimetableInstance


def solve_with_cpsat(
    inst: TimetableInstance, time_limit_sec: int = 600
) -> Dict[str, Any]:
    """T5 & N2: Mô hình đối chứng OR-Tools CP-SAT, báo cáo UB, LB và gap theo M4."""
    model = cp_model.CpModel()
    x: Dict[tuple[str, int, str], Any] = {}

    for c in inst.courses:
        unavail = set(c.unavailable_slots)
        for s in range(inst.num_slots):
            if s in unavail:
                continue
            for r in inst.rooms:
                if c.size <= r.capacity:
                    x[c.id, s, r.id] = model.new_bool_var(f"x_{c.id}_{s}_{r.id}")

    for c in inst.courses:
        vars_c = [
            x[c.id, s, r.id]
            for s in range(inst.num_slots)
            for r in inst.rooms
            if (c.id, s, r.id) in x
        ]
        if not vars_c:
            return {
                "status": "INFEASIBLE",
                "UB": float("inf"),
                "LB": float("inf"),
                "gap": float("inf"),
                "wall_time": 0.0,
            }
        model.add_exactly_one(vars_c)

    for s in range(inst.num_slots):
        for r in inst.rooms:
            vars_sr = [x[c.id, s, r.id] for c in inst.courses if (c.id, s, r.id) in x]
            if vars_sr:
                model.add_at_most_one(vars_sr)

    # Bất đẳng thức clique tự nhiên theo giảng viên và nhóm sinh viên
    by_entity: Dict[tuple[str, str], List[str]] = defaultdict(list)
    for c in inst.courses:
        by_entity[("L", c.lecturer)].append(c.id)
        for g in c.groups:
            by_entity[("G", g)].append(c.id)

    for entity_courses in by_entity.values():
        for s in range(inst.num_slots):
            vars_es = [
                x[cid, s, r.id]
                for cid in entity_courses
                for r in inst.rooms
                if (cid, s, r.id) in x
            ]
            if vars_es:
                model.add_at_most_one(vars_es)

    # Hàm mục tiêu mềm mẫu: hạn chế ca cuối ngày
    penalties = []
    for (cid, s, rid), var in x.items():
        if s % inst.slots_per_day == inst.slots_per_day - 1:
            penalties.append(2 * var)
    if penalties:
        model.minimize(cp_model.LinearExpr.sum(penalties))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_sec)
    status = solver.solve(model)

    ub = solver.objective_value if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else float("inf")
    lb = solver.best_objective_bound
    gap = (ub - lb) / max(1e-9, abs(lb)) if ub != float("inf") else float("inf")

    return {
        "status": solver.status_name(status),
        "UB": ub,
        "LB": lb,
        "gap": gap,
        "wall_time": solver.wall_time,
    }