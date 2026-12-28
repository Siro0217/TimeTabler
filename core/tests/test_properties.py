from hypothesis import given, strategies as st
from timetabler_core import (
    Course,
    Room,
    TimetableInstance,
    assign_rooms_for_slot,
    dsatur_coloring,
)


@given(
    course_sizes=st.lists(st.integers(10, 100), min_size=1, max_size=8),
    room_caps=st.lists(st.integers(10, 120), min_size=1, max_size=8),
)
def test_hall_greedy_room_assignment_property(course_sizes, room_caps):
    """R3: Kiểm thử thuộc tính định lý Hall cho phân phòng tham lam (T4)."""
    courses = [Course(f"C{i}", f"L{i}", sz, ()) for i, sz in enumerate(course_sizes)]
    rooms = [Room(f"R{j}", cap) for j, cap in enumerate(room_caps)]
    inst = TimetableInstance(courses, rooms, num_slots=4)

    res = assign_rooms_for_slot(inst, [c.id for c in courses])
    s_courses = sorted(course_sizes, reverse=True)
    s_rooms = sorted(room_caps, reverse=True)
    hall_holds = len(s_courses) <= len(s_rooms) and all(
        c <= r for c, r in zip(s_courses, s_rooms)
    )

    if hall_holds:
        assert res is not None
        assert len(res) == len(courses)
        assert len(set(res.values())) == len(courses)
        for cid, rid in res.items():
            assert inst.course_map[cid].size <= inst.room_map[rid].capacity
    else:
        assert res is None


@given(n=st.integers(2, 12), seed=st.integers(0, 1000))
def test_dsatur_valid_and_upper_bound(n, seed):
    """R3: Mọi phép tô DSATUR đều hợp lệ và dùng ≤ Δ(G) + 1 màu."""
    import random
    rng = random.Random(seed)
    courses = [
        Course(f"C{i}", f"L{rng.randrange(max(1, n // 2))}", 30, (f"G{rng.randrange(3)}",))
        for i in range(n)
    ]
    rooms = [Room("R1", 100)]
    inst = TimetableInstance(courses, rooms, num_slots=n)
    colors = dsatur_coloring(inst)
    for u, nbrs in inst.adj.items():
        for v in nbrs:
            assert colors[u] != colors[v]
    max_deg = max((len(v) for v in inst.adj.values()), default=0)
    assert len(set(colors.values())) <= max_deg + 1