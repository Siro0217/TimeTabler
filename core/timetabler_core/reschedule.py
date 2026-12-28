from __future__ import annotations
from collections import defaultdict
from typing import Dict, List, Optional, Tuple
from .models import TimetableInstance
from .room_assignment import assign_rooms_for_slot


def local_reschedule(
    inst: TimetableInstance,
    current_schedule: Dict[str, Tuple[int, str]],
    lecturer_id: str,
    busy_slot: int,
) -> Optional[Tuple[Dict[str, Tuple[int, str]], List[str]]]:
    """F4 & N4: Xếp lại cục bộ khi giảng viên báo bận, cực tiểu số lớp thay đổi (< 5s).

    Trả về (lịch mới, danh sách course_id bị thay đổi để gửi Push Notification F6).
    """
    affected = [
        cid
        for cid, (s, _) in current_schedule.items()
        if s == busy_slot and inst.course_map[cid].lecturer == lecturer_id
    ]
    if not affected:
        return dict(current_schedule), []

    new_schedule = dict(current_schedule)
    slot_courses: Dict[int, List[str]] = defaultdict(list)
    for cid, (s, _) in new_schedule.items():
        slot_courses[s].append(cid)

    changed: List[str] = []
    for cid in affected:
        slot_courses[busy_slot].remove(cid)
        moved = False
        # Thử di chuyển sang 1 ca hợp lệ không làm dịch chuyển lớp khác (đổi đúng 1 lớp)
        for target_s in range(inst.num_slots):
            if target_s == busy_slot or target_s in inst.course_map[cid].unavailable_slots:
                continue
            if any(other in inst.adj[cid] for other in slot_courses[target_s]):
                continue
            # Ưu tiên gán vào phòng trống đủ sức chứa để chỉ đổi đúng 1 lớp
            occupied_rooms = {new_schedule[other][1] for other in slot_courses[target_s]}
            free_rooms = [
                r
                for r in inst.rooms
                if r.id not in occupied_rooms and r.capacity >= inst.course_map[cid].size
            ]
            if free_rooms:
                best_room = min(free_rooms, key=lambda r: r.capacity)
                slot_courses[target_s].append(cid)
                new_schedule[cid] = (target_s, best_room.id)
                if cid not in changed:
                    changed.append(cid)
                moved = True
                break
            rooms = assign_rooms_for_slot(inst, slot_courses[target_s] + [cid])
            if rooms is not None:
                slot_courses[target_s].append(cid)
                for c_in_slot, r_id in rooms.items():
                    if new_schedule.get(c_in_slot) != (target_s, r_id):
                        new_schedule[c_in_slot] = (target_s, r_id)
                        if c_in_slot not in changed:
                            changed.append(c_in_slot)
                moved = True
                break
        if not moved:
            return None

    return new_schedule, changed