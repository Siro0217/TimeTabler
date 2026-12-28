from __future__ import annotations
from typing import Dict, List, Optional
from .models import TimetableInstance


def assign_rooms_for_slot(
    inst: TimetableInstance, course_ids: List[str]
) -> Optional[Dict[str, str]]:
    """T4: Phân phòng tham lam tối ưu theo điều kiện Hall cho đồ thị lân cận lồng nhau.

    Sắp xếp lớp theo sĩ số giảm dần và phòng theo sức chứa giảm dần, sau đó ghép 1-1.
    """
    if len(course_ids) > len(inst.sorted_rooms):
        return None
    sorted_courses = sorted(
        course_ids, key=lambda cid: inst.course_map[cid].size, reverse=True
    )
    assignment: Dict[str, str] = {}
    for cid, room in zip(sorted_courses, inst.sorted_rooms):
        if inst.course_map[cid].size > room.capacity:
            return None
        assignment[cid] = room.id
    return assignment