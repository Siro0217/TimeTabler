from pydantic import BaseModel
from typing import Dict, List, Tuple


class CourseIn(BaseModel):
    id: str
    lecturer: str
    size: int
    groups: list[str]
    preference: str | None = None


class RoomIn(BaseModel):
    id: str
    capacity: int


class SolveRequest(BaseModel):
    courses: List[CourseIn]
    rooms: List[RoomIn]
    num_slots: int = 30
    slots_per_day: int = 6
    sa_iterations: int = 3000


class RobustSolveRequest(SolveRequest):
    w_soft: float = 1.0
    w_fair: float = 2.0
    w_robust: float = 3.0
    default_busy_prob: float = 0.05


class BoundsRequest(BaseModel):
    courses: List[CourseIn]
    rooms: List[RoomIn]
    num_slots: int = 30
    slots_per_day: int = 6


class ConflictCheckRequest(BaseModel):
    schedule: Dict[str, Tuple[int, str]]
    course_id: str
    target_slot: int
    target_room: str
    courses: List[CourseIn] | None = None
    rooms: List[RoomIn] | None = None
    num_slots: int = 36
    slots_per_day: int = 6


class RescheduleRequest(BaseModel):
    schedule: Dict[str, Tuple[int, str]]
    lecturer_id: str
    busy_slot: int
    courses: List[CourseIn] | None = None
    rooms: List[RoomIn] | None = None
    num_slots: int = 36
    slots_per_day: int = 6
