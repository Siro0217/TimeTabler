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


class ConflictCheckRequest(BaseModel):
    schedule: Dict[str, Tuple[int, str]]
    course_id: str
    target_slot: int
    target_room: str


class RescheduleRequest(BaseModel):
    schedule: Dict[str, Tuple[int, str]]
    lecturer_id: str
    busy_slot: int