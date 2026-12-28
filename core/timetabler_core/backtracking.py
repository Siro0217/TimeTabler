from __future__ import annotations
from collections import defaultdict
import time
from typing import Dict, List, Optional, Set, Tuple
from .models import TimetableInstance
from .room_assignment import assign_rooms_for_slot


def solve_backtracking(
    inst: TimetableInstance, time_limit: float = 10.0
) -> Optional[Dict[str, Tuple[int, str]]]:
    """T2: Quay lui với MRV, bậc lớn nhất và kiểm tra tiến (Forward Checking)."""
    start_time = time.perf_counter()
    domains: Dict[str, Set[int]] = {
        c.id: set(range(inst.num_slots)) - set(c.unavailable_slots)
        for c in inst.courses
    }
    slot_assignment: Dict[str, int] = {}
    slot_courses: Dict[int, List[str]] = defaultdict(list)

    def backtrack() -> bool:
        if time.perf_counter() - start_time > time_limit:
            return False
        if len(slot_assignment) == len(inst.courses):
            return True

        unassigned = [cid for cid in domains if cid not in slot_assignment]
        u = min(unassigned, key=lambda x: (len(domains[x]), -len(inst.adj[x])))

        for s in list(domains[u]):
            if assign_rooms_for_slot(inst, slot_courses[s] + [u]) is None:
                continue

            removed: List[Tuple[str, int]] = []
            wipeout = False
            for v in inst.adj[u]:
                if v not in slot_assignment and s in domains[v]:
                    domains[v].remove(s)
                    removed.append((v, s))
                    if not domains[v]:
                        wipeout = True
                        break

            if not wipeout:
                slot_assignment[u] = s
                slot_courses[s].append(u)
                if backtrack():
                    return True
                slot_courses[s].pop()
                del slot_assignment[u]

            for v, val in removed:
                domains[v].add(val)
        return False

    if not backtrack():
        return None

    result: Dict[str, Tuple[int, str]] = {}
    for s, cids in slot_courses.items():
        rooms = assign_rooms_for_slot(inst, cids)
        if rooms is None:
            return None
        for cid, rid in rooms.items():
            result[cid] = (s, rid)
    return result