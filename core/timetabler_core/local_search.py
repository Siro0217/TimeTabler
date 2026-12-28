from __future__ import annotations
from collections import defaultdict, deque
import math
import random
from typing import Dict, List, Set, Tuple
from .models import TimetableInstance
from .room_assignment import assign_rooms_for_slot


def lecturer_penalty(slots: Set[int], slots_per_day: int) -> int:
    """Hàm phạt mềm: dạy > 3 ca liên tiếp (+10) và dạy ca cuối ngày (+2)."""
    pen = 0
    by_day: Dict[int, List[int]] = defaultdict(list)
    for s in slots:
        day, period = divmod(s, slots_per_day)
        by_day[day].append(period)
        if period == slots_per_day - 1:
            pen += 2
    for periods in by_day.values():
        periods.sort()
        streak = 1
        for i in range(1, len(periods)):
            if periods[i] == periods[i - 1] + 1:
                streak += 1
                if streak > 3:
                    pen += 10
            else:
                streak = 1
    return pen


def total_soft_penalty(
    inst: TimetableInstance, schedule: Dict[str, Tuple[int, str]]
) -> int:
    lec_slots: Dict[str, Set[int]] = defaultdict(set)
    for cid, (s, _) in schedule.items():
        lec_slots[inst.course_map[cid].lecturer].add(s)
    return sum(lecturer_penalty(sl, inst.slots_per_day) for sl in lec_slots.values())


def simulated_annealing_kempe(
    inst: TimetableInstance,
    init_schedule: Dict[str, Tuple[int, str]],
    max_iter: int = 5000,
    seed: int = 42,
) -> Tuple[Dict[str, Tuple[int, str]], int]:
    """T6: Luyện kim mô phỏng với lân cận chuỗi Kempe và đánh giá gia tăng O(deg)."""
    rng = random.Random(seed)
    slot_of: Dict[str, int] = {cid: s for cid, (s, _) in init_schedule.items()}
    slot_courses: Dict[int, Set[str]] = defaultdict(set)
    lec_slots: Dict[str, Set[int]] = defaultdict(set)

    for cid, s in slot_of.items():
        slot_courses[s].add(cid)
        lec_slots[inst.course_map[cid].lecturer].add(s)

    cur_pen = sum(lecturer_penalty(sl, inst.slots_per_day) for sl in lec_slots.values())
    best_slot_of = dict(slot_of)
    best_pen = cur_pen

    course_ids = [c.id for c in inst.courses]
    temp = 50.0
    alpha = 0.999

    for _ in range(max_iter):
        if not course_ids:
            break
        u = rng.choice(course_ids)
        s1 = slot_of[u]
        s2 = rng.randrange(inst.num_slots)
        if s1 == s2:
            continue

        # Xây dựng chuỗi Kempe trên 2 màu (s1, s2)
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
        if (
            assign_rooms_for_slot(inst, list(new_s1)) is None
            or assign_rooms_for_slot(inst, list(new_s2)) is None
        ):
            continue

        affected_lecs = {inst.course_map[x].lecturer for x in chain}
        old_part = sum(
            lecturer_penalty(lec_slots[l], inst.slots_per_day) for l in affected_lecs
        )

        for x in chain:
            lec_slots[inst.course_map[x].lecturer].remove(slot_of[x])
        for x in chain:
            new_s = s2 if slot_of[x] == s1 else s1
            lec_slots[inst.course_map[x].lecturer].add(new_s)

        new_part = sum(
            lecturer_penalty(lec_slots[l], inst.slots_per_day) for l in affected_lecs
        )
        delta = new_part - old_part

        if delta <= 0 or rng.random() < math.exp(-delta / max(temp, 1e-9)):
            for x in chain:
                slot_of[x] = s2 if slot_of[x] == s1 else s1
            slot_courses[s1], slot_courses[s2] = new_s1, new_s2
            cur_pen += delta
            if cur_pen < best_pen:
                best_pen = cur_pen
                best_slot_of = dict(slot_of)
        else:
            for x in chain:
                new_s = s2 if slot_of[x] == s1 else s1
                lec_slots[inst.course_map[x].lecturer].remove(new_s)
            for x in chain:
                lec_slots[inst.course_map[x].lecturer].add(slot_of[x])

        temp *= alpha

    final_slot_courses: Dict[int, List[str]] = defaultdict(list)
    for cid, s in best_slot_of.items():
        final_slot_courses[s].append(cid)
    final_schedule: Dict[str, Tuple[int, str]] = {}
    for s, cids in final_slot_courses.items():
        rooms = assign_rooms_for_slot(inst, cids)
        assert rooms is not None
        for cid, rid in rooms.items():
            final_schedule[cid] = (s, rid)
    return final_schedule, best_pen


def check_move_conflict(
    inst: TimetableInstance,
    schedule: Dict[str, Tuple[int, str]],
    course_id: str,
    target_slot: int,
    target_room: str,
) -> List[str]:
    """F3 & N4: Kiểm tra xung đột tức thời khi kéo thả (< 1ms)."""
    errors: List[str] = []
    c = inst.course_map[course_id]
    if target_slot in c.unavailable_slots:
        errors.append(f"Lớp {course_id} không khả dụng ở ca {target_slot}.")
    if c.size > inst.room_map[target_room].capacity:
        errors.append(
            f"Quá sức chứa phòng {target_room} ({c.size} > {inst.room_map[target_room].capacity})."
        )
    for other_id, (s, r) in schedule.items():
        if other_id == course_id or s != target_slot:
            continue
        if r == target_room:
            errors.append(f"Trùng phòng {target_room} với lớp {other_id}.")
        if other_id in inst.adj[course_id]:
            errors.append(f"Xung đột giảng viên/sinh viên với lớp {other_id}.")
    return errors