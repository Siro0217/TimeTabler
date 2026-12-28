"""Phần mở rộng (Ảnh 5):
1. Sinh cột (Column Generation) & Nhánh–giá (Branch-and-Price) cho cận LP chặt hơn.
2. Xếp lịch bền vững (Robust Timetabling) & Đa mục tiêu công bằng giữa giảng viên.
"""
from __future__ import annotations

from collections import defaultdict, deque
import math
import random
import statistics
import time
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple

from .coloring import dsatur_coloring, find_large_clique
from .local_search import lecturer_penalty
from .models import TimetableInstance
from .room_assignment import assign_rooms_for_slot


def _solve_rmp_glop(
    course_ids: List[str],
    columns: List[FrozenSet[str]],
) -> Optional[Tuple[float, List[float], List[float]]]:
    """Giải bài toán Master thu gọn (RMP) bằng OR-Tools GLOP, trả (obj, primals, duals)."""
    try:
        from ortools.linear_solver import pywraplp
    except ImportError:
        return None

    solver = pywraplp.Solver.CreateSolver("GLOP")
    if solver is None:
        return None

    n_cols = len(columns)
    lambdas = [solver.NumVar(0.0, solver.infinity(), f"l_{j}") for j in range(n_cols)]

    cover_map: Dict[str, List[int]] = {cid: [] for cid in course_ids}
    for j, col in enumerate(columns):
        for cid in col:
            cover_map[cid].append(j)

    constrs = []
    for cid in course_ids:
        ct = solver.Constraint(1.0, solver.infinity(), f"cov_{cid}")
        for j in cover_map[cid]:
            ct.SetCoefficient(lambdas[j], 1.0)
        constrs.append(ct)

    obj = solver.Objective()
    for var in lambdas:
        obj.SetCoefficient(var, 1.0)
    obj.SetMinimization()

    status = solver.Solve()
    if status != pywraplp.Solver.OPTIMAL:
        return None

    primals = [var.solution_value() for var in lambdas]
    duals = [max(0.0, ct.dual_value()) for ct in constrs]
    return obj.Value(), primals, duals


def _solve_rmp_fallback(
    course_ids: List[str],
    columns: List[FrozenSet[str]],
) -> Tuple[float, List[float], List[float]]:
    """Fallback nhẹ khi không có OR-Tools: ước lượng nghiệm/đối ngẫu dựa trên kích thước cột."""
    max_col_size = max((len(c) for c in columns), default=1)
    est = len(course_ids) / max(1, max_col_size)
    primals = [1.0 / max(1, len(columns))] * len(columns)
    duals = [1.0 / max(1, max_col_size)] * len(course_ids)
    return est, primals, duals


def _is_valid_pattern(
    inst: TimetableInstance,
    pattern: List[str],
    extra_adj: Dict[str, Set[str]],
    same_groups: Dict[str, Set[str]],
) -> bool:
    pat_set = set(pattern)
    for u in pattern:
        if any(v in pat_set for v in extra_adj[u]):
            return False
        if not same_groups[u].issubset(pat_set):
            return False
    return assign_rooms_for_slot(inst, pattern) is not None


def _build_same_groups(
    course_ids: List[str],
    same_pairs: Set[Tuple[str, str]],
) -> Dict[str, Set[str]]:
    parent: Dict[str, str] = {c: c for c in course_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for a, b in same_pairs:
        if a in parent and b in parent:
            union(a, b)

    buckets: Dict[str, Set[str]] = defaultdict(set)
    for c in course_ids:
        buckets[find(c)].add(c)
    return {c: buckets[find(c)] for c in course_ids}


def _solve_pricing(
    inst: TimetableInstance,
    duals: Dict[str, float],
    extra_adj: Dict[str, Set[str]],
    same_groups: Dict[str, Set[str]],
    time_budget: float = 0.05,
) -> Tuple[float, FrozenSet[str]]:
    """Bài toán con Pricing: tìm mẫu ca (tập độc lập thỏa Hall) cực đại hóa Σ π_l."""
    t0 = time.perf_counter()
    # Gom các đỉnh bắt buộc đi cùng nhau (same_pairs) thành siêu nút
    seen_rep: Set[str] = set()
    super_nodes: List[Tuple[str, List[str], float, int]] = []
    for c in inst.courses:
        grp = sorted(same_groups[c.id])
        rep = grp[0]
        if rep in seen_rep:
            continue
        seen_rep.add(rep)
        # Siêu nút tự mâu thuẫn nếu 2 đỉnh trong nhóm có cạnh cấm hoặc không xếp nổi phòng
        grp_set = set(grp)
        invalid = False
        for u in grp:
            if any(v in grp_set for v in extra_adj[u]):
                invalid = True
                break
        if invalid or assign_rooms_for_slot(inst, grp) is None:
            continue
        weight = sum(duals.get(u, 0.0) for u in grp)
        if weight <= 1e-9:
            continue
        max_sz = max(inst.course_map[u].size for u in grp)
        super_nodes.append((rep, grp, weight, max_sz))

    # Tiền xử lý danh sách xung đột giữa các siêu nút
    sn_adj: Dict[str, Set[str]] = {rep: set() for rep, _, _, _ in super_nodes}
    rep_members: Dict[str, List[str]] = {rep: grp for rep, grp, _, _ in super_nodes}
    for i in range(len(super_nodes)):
        r1, g1, _, _ = super_nodes[i]
        for j in range(i + 1, len(super_nodes)):
            r2, g2, _, _ = super_nodes[j]
            g2_set = set(g2)
            if any(v in g2_set for u in g1 for v in extra_adj[u]):
                sn_adj[r1].add(r2)
                sn_adj[r2].add(r1)

    super_nodes.sort(key=lambda item: (item[2], -item[3]), reverse=True)
    sn_weight: Dict[str, float] = {rep: w for rep, _, w, _ in super_nodes}
    best_weight = 0.0
    best_members: Set[str] = set()
    max_rooms = len(inst.sorted_rooms)

    # Khởi tạo nhanh bằng nhiều lượt tham lam (cải thiện cận tốt ngay từ đầu)
    n_starts = min(15, len(super_nodes)) if len(super_nodes) <= 100 else 3
    for start_idx in range(n_starts):
        if (time.perf_counter() - t0) > time_budget:
            break
        chosen_reps: List[str] = []
        chosen_members: List[str] = []
        cur_w = 0.0
        banned: Set[str] = set()
        order = super_nodes[start_idx:] + super_nodes[:start_idx]
        for rep, grp, w, _ in order:
            if rep in banned or len(chosen_members) + len(grp) > max_rooms:
                continue
            cand = chosen_members + grp
            if assign_rooms_for_slot(inst, cand) is None:
                continue
            chosen_reps.append(rep)
            chosen_members = cand
            cur_w += w
            banned.add(rep)
            banned.update(sn_adj[rep])
        if cur_w > best_weight:
            best_weight = cur_w
            best_members = set(chosen_members)

    # Nhánh–cận chính xác (giới hạn thời gian time_budget)
    reps_order = [r for r, _, _, _ in super_nodes]
    suffix_sum = [0.0] * (len(reps_order) + 1)
    for i in range(len(reps_order) - 1, -1, -1):
        suffix_sum[i] = suffix_sum[i + 1] + sn_weight[reps_order[i]]

    nodes_visited = 0
    timed_out = False

    def dfs(idx: int, cur_members: List[str], cur_w: float, banned: Set[str]) -> None:
        nonlocal best_weight, best_members, nodes_visited, timed_out
        if timed_out:
            return
        nodes_visited += 1
        if nodes_visited % 200 == 0 and (time.perf_counter() - t0) > time_budget:
            timed_out = True
            return
        if cur_w > best_weight + 1e-9:
            best_weight = cur_w
            best_members = set(cur_members)
        if idx >= len(reps_order) or cur_w + suffix_sum[idx] <= best_weight + 1e-7:
            return
        if len(cur_members) >= max_rooms:
            return

        rep = reps_order[idx]
        grp = rep_members[rep]
        if rep not in banned and len(cur_members) + len(grp) <= max_rooms:
            cand = cur_members + grp
            if assign_rooms_for_slot(inst, cand) is not None:
                new_banned = banned | {rep} | sn_adj[rep]
                dfs(idx + 1, cand, cur_w + sn_weight[rep], new_banned)

        dfs(idx + 1, cur_members, cur_w, banned)

    if len(reps_order) <= 120:
        dfs(0, [], 0.0, set())

    return best_weight, frozenset(best_members)


def _initial_columns(
    inst: TimetableInstance,
    extra_adj: Dict[str, Set[str]],
    same_groups: Dict[str, Set[str]],
) -> Optional[List[FrozenSet[str]]]:
    """Khởi tạo cột bằng các mẫu ca từ tô màu DSATUR (tách nếu vượt Hall)."""
    course_ids = [c.id for c in inst.courses]
    cols_set: Set[FrozenSet[str]] = set()

    # Cột đơn / theo nhóm ép chung (bảo đảm bài toán Master luôn khả thi nếu hợp lệ)
    seen_rep: Set[str] = set()
    for cid in course_ids:
        grp = sorted(same_groups[cid])
        rep = grp[0]
        if rep in seen_rep:
            continue
        seen_rep.add(rep)
        grp_set = set(grp)
        if any(v in grp_set for u in grp for v in extra_adj[u]):
            return None
        if assign_rooms_for_slot(inst, grp) is None:
            return None
        cols_set.add(frozenset(grp))

    # Bổ sung mẫu ca từ tô màu DSATUR
    dsat = dsatur_coloring(inst)
    by_color: Dict[int, List[str]] = defaultdict(list)
    for cid, col_id in dsat.items():
        by_color[col_id].append(cid)
    for group in by_color.values():
        packed: List[str] = []
        used_in_pack: Set[str] = set()
        for cid in sorted(group, key=lambda x: inst.course_map[x].size, reverse=True):
            if cid in used_in_pack:
                continue
            sg = sorted(same_groups[cid])
            if not set(sg).isdisjoint(used_in_pack):
                continue
            cand = packed + sg
            if _is_valid_pattern(inst, cand, extra_adj, same_groups):
                packed = cand
                used_in_pack.update(sg)
        if packed:
            cols_set.add(frozenset(packed))

    return sorted(cols_set, key=lambda s: (-len(s), sorted(s)))


def lecturer_schedule_columns(
    inst: TimetableInstance,
    lecturer_id: str,
    max_cols: int = 32,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Sinh tập cột lịch khả thi cho một giảng viên kèm chi phí phạt mềm chính xác."""
    lec_courses = [c for c in inst.courses if c.lecturer == lecturer_id]
    if not lec_courses or inst.num_slots <= 0:
        return []

    rng = random.Random(seed)
    seen: Set[Tuple[int, ...]] = set()
    columns: List[Dict[str, Any]] = []
    avail_lists = [
        [s for s in range(inst.num_slots) if s not in c.unavailable_slots]
        for c in lec_courses
    ]
    if any(not a for a in avail_lists):
        return []

    # Chiến lược ưu tiên tránh ca cuối ngày và rải đều giữa các ngày
    for attempt in range(max_cols * 4):
        if len(columns) >= max_cols:
            break
        used: Set[int] = set()
        assignment: Dict[str, int] = {}
        ok = True
        order = list(range(len(lec_courses)))
        if attempt > 0:
            rng.shuffle(order)
        for i in order:
            choices = [s for s in avail_lists[i] if s not in used]
            if not choices:
                ok = False
                break
            if attempt == 0:
                choices.sort(key=lambda s: (s % inst.slots_per_day == inst.slots_per_day - 1, s))
                pick = choices[0]
            else:
                pick = rng.choice(choices)
            used.add(pick)
            assignment[lec_courses[i].id] = pick
        if not ok:
            continue
        sig = tuple(assignment[c.id] for c in lec_courses)
        if sig in seen:
            continue
        seen.add(sig)
        pen = lecturer_penalty(set(sig), inst.slots_per_day)
        columns.append({"lecturer": lecturer_id, "assignment": assignment, "cost": pen})

    columns.sort(key=lambda col: int(col["cost"]))
    return columns


def column_generation_lp(
    inst: TimetableInstance,
    max_iters: int = 40,
    time_limit: float = 5.0,
    same_pairs: Optional[Set[Tuple[str, str]]] = None,
    diff_pairs: Optional[Set[Tuple[str, str]]] = None,
) -> Dict[str, Any]:
    """Sinh cột (Column Generation) giải nới lỏng LP Set Covering với mẫu ca thỏa Hall."""
    course_ids = [c.id for c in inst.courses]
    if not course_ids:
        return {
            "lp_value": 0.0,
            "primals": [],
            "columns": [],
            "num_columns": 0,
            "iterations": 0,
            "feasible": True,
        }

    same_set = same_pairs or set()
    diff_set = diff_pairs or set()
    extra_adj: Dict[str, Set[str]] = {c: set(inst.adj[c]) for c in course_ids}
    for u, v in diff_set:
        if u in extra_adj and v in extra_adj and u != v:
            extra_adj[u].add(v)
            extra_adj[v].add(u)

    same_groups = _build_same_groups(course_ids, same_set)
    init_cols = _initial_columns(inst, extra_adj, same_groups)
    if init_cols is None:
        return {
            "lp_value": float("inf"),
            "primals": [],
            "columns": [],
            "num_columns": 0,
            "iterations": 0,
            "feasible": False,
        }

    columns: List[FrozenSet[str]] = init_cols
    seen_cols: Set[FrozenSet[str]] = set(columns)
    t0 = time.perf_counter()
    obj_val = float(len(columns))
    primals: List[float] = []
    iters = 0
    pricing_converged = False
    pricing_exact = len(course_ids) <= 120

    for it in range(1, max_iters + 1):
        if (time.perf_counter() - t0) > time_limit:
            break
        iters = it
        rmp_res = _solve_rmp_glop(course_ids, columns)
        if rmp_res is None:
            obj_val, primals, dual_list = _solve_rmp_fallback(course_ids, columns)
            break
        obj_val, primals, dual_list = rmp_res
        duals = {cid: dual_list[i] for i, cid in enumerate(course_ids)}

        remaining = max(0.01, time_limit - (time.perf_counter() - t0))
        pricing_w, new_col = _solve_pricing(
            inst,
            duals,
            extra_adj,
            same_groups,
            time_budget=min(0.08, remaining),
        )
        if pricing_w <= 1.0 + 1e-6 or not new_col or new_col in seen_cols:
            pricing_converged = pricing_w <= 1.0 + 1e-6
            break
        columns.append(new_col)
        seen_cols.add(new_col)

    # Cận dưới hợp lệ từ khả năng chứa của phòng (chuồng bồ câu: luôn đúng 100%).
    # Giá trị RMP chỉ là cận dưới LP hợp lệ khi pricing hội tụ chính xác (không còn cột giá âm).
    capacity_lb = _capacity_pigeonhole_lb(inst)
    clique_lb = len(find_large_clique(inst))
    is_certified_lp = pricing_exact and pricing_converged
    effective_lb = max(obj_val if is_certified_lp else 0.0, float(capacity_lb), float(clique_lb))

    return {
        "lp_value": round(effective_lb, 4),
        "raw_cg_lp": round(obj_val, 4),
        "certified_lp": is_certified_lp,
        "capacity_lb": capacity_lb,
        "primals": primals,
        "columns": columns,
        "num_columns": len(columns),
        "iterations": iters,
        "feasible": True,
    }


def _capacity_pigeonhole_lb(inst: TimetableInstance) -> int:
    """Cận dưới chuồng bồ câu từ sức chứa phòng: ⌈|{l : n_l ≥ M}| / |{p : cap(p) ≥ M}|⌉."""
    if not inst.courses or not inst.rooms:
        return 0
    best_lb = math.ceil(len(inst.courses) / len(inst.rooms))
    thresholds = {c.size for c in inst.courses}
    for thr in thresholds:
        n_need = sum(1 for c in inst.courses if c.size >= thr)
        n_fit = sum(1 for r in inst.rooms if r.capacity >= thr)
        if n_fit == 0:
            return inst.num_slots + 1
        best_lb = max(best_lb, math.ceil(n_need / n_fit))
    return best_lb


def branch_and_price_slots(
    inst: TimetableInstance,
    max_nodes: int = 25,
    time_limit: float = 10.0,
) -> Dict[str, Any]:
    """Nhánh–giá (Branch-and-Price) kết hợp Sinh cột và phân nhánh Ryan–Foster."""
    t0 = time.perf_counter()
    has_edge = any(bool(nbrs) for nbrs in inst.adj.values())
    lp_assign_bound = 2.0 if has_edge else (1.0 if inst.courses else 0.0)
    clique_lb = len(find_large_clique(inst))
    dsatur_ub = len(set(dsatur_coloring(inst).values())) if inst.courses else 0

    root_cg = column_generation_lp(inst, max_iters=40, time_limit=min(4.0, time_limit))
    cg_lp_root = float(root_cg["lp_value"])
    best_ub = float(dsatur_ub)
    best_lb = float(max(clique_lb, math.ceil(cg_lp_root - 1e-7)))
    total_cols = int(root_cg["num_columns"])
    nodes_explored = 1

    # Hàng đợi phân nhánh Ryan–Foster
    queue: deque[Tuple[Set[Tuple[str, str]], Set[Tuple[str, str]], Dict[str, Any]]] = deque()
    if root_cg["feasible"] and best_lb < best_ub:
        queue.append((set(), set(), root_cg))

    while queue and nodes_explored < max_nodes and (time.perf_counter() - t0) < time_limit:
        same_pairs, diff_pairs, cg_res = queue.popleft()
        node_lb = math.ceil(float(cg_res["lp_value"]) - 1e-7)
        if node_lb >= best_ub:
            continue

        # Tìm cặp (u, v) phân số nhất để phân nhánh Ryan–Foster
        pair_weight: Dict[Tuple[str, str], float] = defaultdict(float)
        primals: List[float] = cg_res["primals"]
        cols: List[FrozenSet[str]] = cg_res["columns"]
        for lam, col in zip(primals, cols):
            if lam <= 1e-6:
                continue
            members = sorted(col)
            for i in range(len(members)):
                for j in range(i + 1, len(members)):
                    pair_weight[(members[i], members[j])] += lam

        frac_pairs = [
            (abs(w - 0.5), pair)
            for pair, w in pair_weight.items()
            if 0.05 < w < 0.95
        ]
        if not frac_pairs:
            # Nghiệm nguyên tại nút này!
            int_val = math.ceil(float(cg_res["raw_cg_lp"]) - 1e-7)
            if int_val < best_ub:
                best_ub = float(int_val)
            continue

        _, (u, v) = min(frac_pairs, key=lambda x: x[0])
        for is_same in (True, False):
            if nodes_explored >= max_nodes or (time.perf_counter() - t0) >= time_limit:
                break
            next_same = set(same_pairs)
            next_diff = set(diff_pairs)
            if is_same:
                next_same.add((u, v))
            else:
                next_diff.add((u, v))
            child_res = column_generation_lp(
                inst,
                max_iters=20,
                time_limit=max(0.2, (time_limit - (time.perf_counter() - t0)) / 2),
                same_pairs=next_same,
                diff_pairs=next_diff,
            )
            nodes_explored += 1
            total_cols = max(total_cols, int(child_res["num_columns"]))
            if child_res["feasible"]:
                child_lb = math.ceil(float(child_res["lp_value"]) - 1e-7)
                if child_lb < best_ub:
                    queue.append((next_same, next_diff, child_res))

    if not queue and best_ub < float("inf"):
        best_lb = max(best_lb, best_ub) if nodes_explored < max_nodes else best_lb

    # Chỉ dùng cg_lp_bound làm chứng nhận vô nghiệm khi là cận dưới hợp lệ
    return {
        "lp_assign_bound": lp_assign_bound,
        "clique_bound": clique_lb,
        "cg_lp_bound": round(cg_lp_root, 4),
        "raw_cg_lp": root_cg.get("raw_cg_lp", cg_lp_root),
        "certified_lp": root_cg.get("certified_lp", False),
        "capacity_lb": root_cg.get("capacity_lb", 0),
        "dsatur_ub": dsatur_ub,
        "bp_lb": round(min(best_lb, best_ub) if best_ub > 0 else best_lb, 4),
        "bp_ub": round(best_ub, 4),
        "nodes": nodes_explored,
        "num_columns": total_cols,
        "elapsed_s": round(time.perf_counter() - t0, 4),
        "certifies_infeasible": cg_lp_root > inst.num_slots + 1e-6,
    }


def _backup_disruption_cost(
    inst: TimetableInstance,
    slot_courses: Dict[int, Set[str]],
    room_of: Dict[str, str],
    cid: str,
) -> float:
    """Chi phí xáo trộn khi giảng viên bận đột xuất ở ca của lớp `cid`."""
    c = inst.course_map[cid]
    cur_s = next((s for s, cset in slot_courses.items() if cid in cset), -1)
    best_cost = 6.0  # Không có ca dự phòng 1-bước (mong manh / fragile)

    for target_s in range(inst.num_slots):
        if target_s == cur_s or target_s in c.unavailable_slots:
            continue
        if any(other in inst.adj[cid] for other in slot_courses[target_s]):
            continue
        occupied = {room_of[other] for other in slot_courses[target_s]}
        if any(r.id not in occupied and r.capacity >= c.size for r in inst.rooms):
            return 1.0  # Dời đúng 1 lớp, giữ nguyên phòng của mọi lớp khác
        if assign_rooms_for_slot(inst, list(slot_courses[target_s]) + [cid]) is not None:
            best_cost = min(best_cost, 2.0)  # Phải đổi phòng thêm trong ca đích

    return best_cost


def evaluate_robustness_and_fairness(
    inst: TimetableInstance,
    schedule: Dict[str, Tuple[int, str]],
    busy_probs: Optional[Dict[Tuple[str, int], float]] = None,
    default_prob: float = 0.05,
) -> Dict[str, Any]:
    """Đánh giá kỳ vọng thay đổi khi GV bận và độ công bằng tải/phạt giữa giảng viên."""
    all_lecs = sorted({c.lecturer for c in inst.courses})
    if not schedule or not all_lecs:
        return {
            "total_soft_penalty": 0,
            "max_lecturer_penalty": 0,
            "min_lecturer_penalty": 0,
            "penalty_spread": 0,
            "penalty_std": 0.0,
            "expected_disruption": 0.0,
            "fragile_courses": 0,
            "jain_fairness": 1.0,
        }

    slot_courses: Dict[int, Set[str]] = defaultdict(set)
    room_of: Dict[str, str] = {}
    lec_slots: Dict[str, Set[int]] = {lec: set() for lec in all_lecs}
    for cid, (s, r) in schedule.items():
        slot_courses[s].add(cid)
        room_of[cid] = r
        lec_slots[inst.course_map[cid].lecturer].add(s)

    lec_pens = [lecturer_penalty(lec_slots[lec], inst.slots_per_day) for lec in all_lecs]
    total_pen = sum(lec_pens)
    max_pen = max(lec_pens)
    min_pen = min(lec_pens)
    spread = max_pen - min_pen
    std_pen = statistics.stdev(lec_pens) if len(lec_pens) > 1 else 0.0

    # Chỉ số công bằng Jain trên độ thuận lợi u_g = 1 / (1 + Π_g)
    comforts = [1.0 / (1.0 + p) for p in lec_pens]
    sum_c = sum(comforts)
    sum_c2 = sum(u * u for u in comforts)
    jain = (sum_c * sum_c) / (len(comforts) * sum_c2) if sum_c2 > 0 else 1.0

    # Kỳ vọng số thay đổi E[Δ(σ)] khi giảng viên vắng đột xuất theo phân phối xác suất
    expected_disruption = 0.0
    fragile = 0
    for cid, (s, _) in schedule.items():
        lec = inst.course_map[cid].lecturer
        if busy_probs is not None and (lec, s) in busy_probs:
            p_abs = busy_probs[(lec, s)]
        else:
            is_last = (s % inst.slots_per_day) == (inst.slots_per_day - 1)
            p_abs = default_prob * (1.5 if is_last else 1.0)
        d_cost = _backup_disruption_cost(inst, slot_courses, room_of, cid)
        if d_cost >= 6.0:
            fragile += 1
        expected_disruption += p_abs * d_cost

    return {
        "total_soft_penalty": total_pen,
        "max_lecturer_penalty": max_pen,
        "min_lecturer_penalty": min_pen,
        "penalty_spread": spread,
        "penalty_std": round(std_pen, 4),
        "expected_disruption": round(expected_disruption, 4),
        "fragile_courses": fragile,
        "jain_fairness": round(jain, 4),
    }


def simulated_annealing_robust_fair(
    inst: TimetableInstance,
    init_schedule: Dict[str, Tuple[int, str]],
    max_iter: int = 3000,
    seed: int = 42,
    w_soft: float = 1.0,
    w_fair: float = 2.0,
    w_robust: float = 3.0,
    busy_probs: Optional[Dict[Tuple[str, int], float]] = None,
    default_prob: float = 0.05,
) -> Tuple[Dict[str, Tuple[int, str]], Dict[str, Any]]:
    """Tối ưu đa mục tiêu: phạt mềm + công bằng giữa GV (min-max) + bền vững E[Δ]."""
    if not init_schedule or not inst.courses:
        return {}, evaluate_robustness_and_fairness(inst, {}, busy_probs, default_prob)

    rng = random.Random(seed)
    all_lecs = sorted({c.lecturer for c in inst.courses})
    slot_of: Dict[str, int] = {cid: s for cid, (s, _) in init_schedule.items()}
    room_of: Dict[str, str] = {cid: r for cid, (_, r) in init_schedule.items()}
    slot_courses: Dict[int, Set[str]] = defaultdict(set)
    lec_slots: Dict[str, Set[int]] = {lec: set() for lec in all_lecs}
    lec_pen_map: Dict[str, int] = {}

    for cid, s in slot_of.items():
        slot_courses[s].add(cid)
        lec_slots[inst.course_map[cid].lecturer].add(s)

    for lec in all_lecs:
        lec_pen_map[lec] = lecturer_penalty(lec_slots[lec], inst.slots_per_day)

    def _prob_of(cid: str, s: int) -> float:
        lec = inst.course_map[cid].lecturer
        if busy_probs is not None and (lec, s) in busy_probs:
            return busy_probs[(lec, s)]
        is_last = (s % inst.slots_per_day) == (inst.slots_per_day - 1)
        return default_prob * (1.5 if is_last else 1.0)

    def _estimate_robust(slots_map: Dict[str, int], sc_map: Dict[int, Set[str]]) -> float:
        """Ước lượng nhanh kỳ vọng xáo trộn E[Δ] dùng kiểm tra phòng nhanh."""
        total = 0.0
        n_rooms = len(inst.rooms)
        max_cap = inst.sorted_rooms[0].capacity if inst.sorted_rooms else 0
        for cid, cur_s in slots_map.items():
            c = inst.course_map[cid]
            d_cost = 6.0
            for target_s in range(inst.num_slots):
                if target_s == cur_s or target_s in c.unavailable_slots:
                    continue
                if len(sc_map[target_s]) >= n_rooms or c.size > max_cap:
                    continue
                if any(other in inst.adj[cid] for other in sc_map[target_s]):
                    continue
                # Có ít nhất một ca khác chứa được lớp này mà không xung đột
                d_cost = 1.0
                break
            total += _prob_of(cid, cur_s) * d_cost
        return total

    def _objective(pen_map: Dict[str, int], robust_val: float) -> float:
        tot = sum(pen_map.values())
        mx = max(pen_map.values()) if pen_map else 0
        return w_soft * tot + w_fair * mx + w_robust * robust_val

    cur_rob = _estimate_robust(slot_of, slot_courses)
    cur_obj = _objective(lec_pen_map, cur_rob)
    best_obj = cur_obj
    best_slot_of = dict(slot_of)
    best_room_of = dict(room_of)

    course_ids = [c.id for c in inst.courses]
    temp = 30.0
    alpha = 0.9985

    for _ in range(max_iter):
        u = rng.choice(course_ids)
        s1 = slot_of[u]
        s2 = rng.randrange(inst.num_slots)
        if s1 == s2:
            continue

        # Chuỗi Kempe trên 2 ca (s1, s2)
        chain: Set[str] = {u}
        q: deque[str] = deque([u])
        valid_unavail = True
        while q:
            curr = q.popleft()
            target = s2 if slot_of[curr] == s1 else s1
            if target in inst.course_map[curr].unavailable_slots:
                valid_unavail = False
                break
            for nxt in inst.adj[curr]:
                if nxt not in chain and slot_of[nxt] in (s1, s2):
                    chain.add(nxt)
                    q.append(nxt)
        if not valid_unavail:
            continue

        new_s1 = (slot_courses[s1] - chain) | {x for x in chain if slot_of[x] == s2}
        new_s2 = (slot_courses[s2] - chain) | {x for x in chain if slot_of[x] == s1}
        r1 = assign_rooms_for_slot(inst, list(new_s1))
        if r1 is None:
            continue
        r2 = assign_rooms_for_slot(inst, list(new_s2))
        if r2 is None:
            continue

        affected_lecs = {inst.course_map[x].lecturer for x in chain}
        old_pens = {lec: lec_pen_map[lec] for lec in affected_lecs}
        old_slots_x = {x: slot_of[x] for x in chain}

        # Áp dụng tạm thời
        for x in chain:
            lec = inst.course_map[x].lecturer
            lec_slots[lec].remove(old_slots_x[x])
        for x in chain:
            lec = inst.course_map[x].lecturer
            new_s = s2 if old_slots_x[x] == s1 else s1
            lec_slots[lec].add(new_s)
            slot_of[x] = new_s
        for lec in affected_lecs:
            lec_pen_map[lec] = lecturer_penalty(lec_slots[lec], inst.slots_per_day)

        old_s1, old_s2 = slot_courses[s1], slot_courses[s2]
        slot_courses[s1], slot_courses[s2] = new_s1, new_s2
        new_rob = _estimate_robust(slot_of, slot_courses)
        new_obj = _objective(lec_pen_map, new_rob)
        delta = new_obj - cur_obj

        if delta <= 0 or rng.random() < math.exp(-delta / max(temp, 1e-9)):
            cur_obj = new_obj
            cur_rob = new_rob
            for cid, rid in r1.items():
                room_of[cid] = rid
            for cid, rid in r2.items():
                room_of[cid] = rid
            if cur_obj < best_obj:
                best_obj = cur_obj
                best_slot_of = dict(slot_of)
                best_room_of = dict(room_of)
        else:
            # Hoàn tác
            slot_courses[s1], slot_courses[s2] = old_s1, old_s2
            for x in chain:
                lec = inst.course_map[x].lecturer
                new_s = s2 if old_slots_x[x] == s1 else s1
                lec_slots[lec].remove(new_s)
            for x in chain:
                lec = inst.course_map[x].lecturer
                lec_slots[lec].add(old_slots_x[x])
                slot_of[x] = old_slots_x[x]
            for lec, val in old_pens.items():
                lec_pen_map[lec] = val

        temp *= alpha

    best_schedule: Dict[str, Tuple[int, str]] = {
        cid: (best_slot_of[cid], best_room_of[cid]) for cid in best_slot_of
    }
    metrics = evaluate_robustness_and_fairness(inst, best_schedule, busy_probs, default_prob)
    metrics["composite_objective"] = round(best_obj, 4)
    return best_schedule, metrics
