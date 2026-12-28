from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
from typing import Dict, List, Set, Tuple


@dataclass(frozen=True)
class Course:
    id: str
    lecturer: str
    size: int
    groups: Tuple[str, ...] = ()
    unavailable_slots: Tuple[int, ...] = ()


@dataclass(frozen=True)
class Room:
    id: str
    capacity: int


class TimetableInstance:
    """Mô hình bài toán xếp thời khóa biểu và đồ thị xung đột G = (L, E)."""

    def __init__(
        self,
        courses: List[Course],
        rooms: List[Room],
        num_slots: int,
        slots_per_day: int = 6,
    ) -> None:
        self.courses = courses
        self.rooms = rooms
        self.num_slots = num_slots
        self.slots_per_day = slots_per_day

        self.course_map: Dict[str, Course] = {c.id: c for c in courses}
        self.room_map: Dict[str, Room] = {r.id: r for r in rooms}
        self.sorted_rooms: List[Room] = sorted(
            rooms, key=lambda r: r.capacity, reverse=True
        )

        # Đồ thị xung đột G = (L, E)
        self.adj: Dict[str, Set[str]] = {c.id: set() for c in courses}
        by_lec: Dict[str, List[str]] = defaultdict(list)
        by_grp: Dict[str, List[str]] = defaultdict(list)

        for c in courses:
            by_lec[c.lecturer].append(c.id)
            for g in c.groups:
                by_grp[g].append(c.id)

        for bucket in list(by_lec.values()) + list(by_grp.values()):
            for i in range(len(bucket)):
                for j in range(i + 1, len(bucket)):
                    u, v = bucket[i], bucket[j]
                    self.adj[u].add(v)
                    self.adj[v].add(u)

    def validate(self) -> List[str]:
        """F1: Kiểm tra dữ liệu thiếu hoặc mâu thuẫn trước khi xếp."""
        errors: List[str] = []
        if not self.rooms:
            return ["Danh sách phòng trống."]
        max_cap = self.sorted_rooms[0].capacity
        lec_counts: Dict[str, int] = defaultdict(int)
        for c in self.courses:
            if c.size > max_cap:
                errors.append(
                    f"Lớp {c.id} có sĩ số {c.size} vượt sức chứa phòng lớn nhất ({max_cap})."
                )
            lec_counts[c.lecturer] += 1
        for lec, cnt in lec_counts.items():
            if cnt > self.num_slots:
                errors.append(
                    f"Giảng viên {lec} dạy {cnt} lớp, vượt quá tổng số ca ({self.num_slots})."
                )
        return errors

    def search_space_log10(self) -> float:
        """T1: Tính log10 kích thước không gian tìm kiếm (|S|*|P|)^|L|."""
        import math
        if not self.courses or self.num_slots <= 0 or not self.rooms:
            return 0.0
        return len(self.courses) * math.log10(self.num_slots * len(self.rooms))