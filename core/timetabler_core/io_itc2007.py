from __future__ import annotations
from pathlib import Path
from typing import Dict, List, Set, Tuple
from .models import Course, Room, TimetableInstance


def load_itc2007_ctt(filepath: str | Path) -> TimetableInstance:
    """N1: Đọc file định dạng .ctt của bộ chuẩn ITC 2007 Track 3 (comp01-comp21)."""
    lines = Path(filepath).read_text(encoding="utf-8").splitlines()
    days = 5
    periods_per_day = 6
    section = ""

    raw_courses: Dict[str, Tuple[str, int, int]] = {}  # id -> (lecturer, lectures, students)
    rooms: List[Room] = []
    course_curricula: Dict[str, Set[str]] = {}
    unavail: Dict[str, Set[int]] = {}

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith("END"):
            break
        if line.startswith("Days:"):
            days = int(line.split(":")[1].strip())
        elif line.startswith("Periods_per_day:"):
            periods_per_day = int(line.split(":")[1].strip())
        elif line.endswith(":"):
            section = line[:-1]
        elif section == "COURSES":
            parts = line.split()
            cid, lec, n_lec, _min_days, students = (
                parts[0], parts[1], int(parts[2]), int(parts[3]), int(parts[4])
            )
            raw_courses[cid] = (lec, n_lec, students)
            course_curricula[cid] = set()
            unavail[cid] = set()
        elif section == "ROOMS":
            parts = line.split()
            rooms.append(Room(id=parts[0], capacity=int(parts[1])))
        elif section == "CURRICULA":
            parts = line.split()
            cur_id = parts[0]
            for cid in parts[2:]:
                course_curricula[cid].add(cur_id)
        elif section == "UNAVAILABILITY_CONSTRAINTS":
            parts = line.split()
            cid, day, period = parts[0], int(parts[1]), int(parts[2])
            unavail[cid].add(day * periods_per_day + period)

    # Tách mỗi học phần có k tiết/tuần thành k sự kiện (lecture nodes) cùng nhóm sinh viên
    courses: List[Course] = []
    for cid, (lec, n_lec, students) in raw_courses.items():
        groups = tuple(sorted(course_curricula[cid]))
        u_slots = tuple(sorted(unavail[cid]))
        for k in range(n_lec):
            courses.append(
                Course(
                    id=f"{cid}_{k}",
                    lecturer=lec,
                    size=students,
                    groups=groups + (f"SELF_{cid}",),
                    unavailable_slots=u_slots,
                )
            )

    return TimetableInstance(
        courses=courses,
        rooms=rooms,
        num_slots=days * periods_per_day,
        slots_per_day=periods_per_day,
    )