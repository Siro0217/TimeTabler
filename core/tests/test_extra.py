import math
import random
from pathlib import Path

from timetabler_core import (
    Course,
    Room,
    TimetableInstance,
    check_move_conflict,
    local_reschedule,
    simulated_annealing_kempe,
    solve_backtracking,
)
from timetabler_core.cpsat_reference import solve_with_cpsat
from timetabler_core.io_itc2007 import load_itc2007_ctt
from timetabler_core.local_search import lecturer_penalty, total_soft_penalty


def test_load_itc2007(tmp_path: Path) -> None:
    ctt = tmp_path / "sample.ctt"
    ctt.write_text(
        "\n".join(
            [
                "Name: sample",
                "Courses: 3",
                "Rooms: 2",
                "Days: 2",
                "Periods_per_day: 3",
                "Curricula: 1",
                "Constraints: 1",
                "",
                "COURSES:",
                "C1 T1 2 2 30",
                "C2 T2 1 1 20",
                "C3 T1 1 1 40",
                "",
                "ROOMS:",
                "R1 40",
                "R2 30",
                "",
                "CURRICULA:",
                "Q1 2 C1 C2",
                "",
                "UNAVAILABILITY_CONSTRAINTS:",
                "C2 0 0",
                "",
                "END.",
            ]
        ),
        encoding="utf-8",
    )
    inst = load_itc2007_ctt(ctt)
    assert inst.num_slots == 6
    assert inst.slots_per_day == 3
    assert len(inst.courses) == 4
    assert inst.course_map["C2_0"].unavailable_slots == (0,)
    assert "C1_1" in inst.adj["C1_0"]
    assert "C2_0" in inst.adj["C1_0"]
    assert solve_backtracking(inst) is not None


def test_cpsat_feasible_and_infeasible() -> None:
    feas_inst = TimetableInstance(
        courses=[Course("A", "L1", 30, ("G",)), Course("B", "L1", 20, ("G",))],
        rooms=[Room("R1", 40)],
        num_slots=4,
        slots_per_day=2,
    )
    res_feas = solve_with_cpsat(feas_inst, time_limit_sec=10)
    assert res_feas["status"] in ("OPTIMAL", "FEASIBLE")
    assert res_feas["UB"] == 0

    infeas_inst = TimetableInstance(
        courses=[Course("Big", "L1", 100, ())],
        rooms=[Room("R1", 40)],
        num_slots=2,
        slots_per_day=1,
    )
    res_infeas = solve_with_cpsat(infeas_inst, time_limit_sec=10)
    assert res_infeas["UB"] == math.inf


def test_validate_errors() -> None:
    inst = TimetableInstance(
        courses=[
            Course("A", "L", 100, ()),
            Course("B", "L", 10, ()),
            Course("C", "L", 10, ()),
        ],
        rooms=[Room("R1", 50)],
        num_slots=2,
    )
    assert len(inst.validate()) == 2

    no_rooms = TimetableInstance(courses=[Course("A", "L", 10, ())], rooms=[], num_slots=2)
    assert no_rooms.validate() == ["Danh sách phòng trống."]

    no_courses = TimetableInstance(courses=[], rooms=[Room("R1", 50)], num_slots=2)
    assert no_courses.search_space_log10() == 0.0


def test_backtracking_infeasible_and_timeout() -> None:
    infeas_slots = TimetableInstance(
        courses=[
            Course("A", "L", 10, ()),
            Course("B", "L", 10, ()),
            Course("C", "L", 10, ()),
        ],
        rooms=[Room("R1", 50)],
        num_slots=2,
    )
    assert solve_backtracking(infeas_slots) is None

    infeas_rooms = TimetableInstance(
        courses=[Course("A", "L1", 40, ()), Course("B", "L2", 40, ())],
        rooms=[Room("R1", 50), Room("R2", 10)],
        num_slots=1,
    )
    assert solve_backtracking(infeas_rooms) is None

    sample = TimetableInstance(
        courses=[Course("A", "L1", 20, ()), Course("B", "L2", 20, ())],
        rooms=[Room("R1", 50), Room("R2", 50)],
        num_slots=4,
    )
    assert solve_backtracking(sample, time_limit=-1) is None


def test_conflict_checks_and_penalty() -> None:
    inst = TimetableInstance(
        courses=[
            Course("A", "L", 30, ("G",), (1,)),
            Course("B", "L", 20, ("G",)),
            Course("C", "M", 60, ()),
        ],
        rooms=[Room("R1", 40), Room("R2", 70)],
        num_slots=6,
        slots_per_day=3,
    )
    sched = {"A": (0, "R1"), "B": (2, "R1"), "C": (2, "R2")}

    errs_unavail = check_move_conflict(inst, sched, "A", 1, "R1")
    assert any("khả dụng" in e for e in errs_unavail)

    errs_c = check_move_conflict(inst, sched, "C", 2, "R1")
    assert len(errs_c) == 2

    errs_a = check_move_conflict(inst, sched, "A", 2, "R1")
    assert len(errs_a) == 2

    assert lecturer_penalty({0, 1, 2, 3}, 6) == 10
    assert lecturer_penalty({2}, 3) == 2
    assert total_soft_penalty(inst, sched) == 4


def test_reschedule_edge_cases() -> None:
    inst = TimetableInstance(
        courses=[Course("A", "L", 10, ()), Course("B", "L", 10, ())],
        rooms=[Room("R", 20)],
        num_slots=2,
    )
    sched = {"A": (0, "R"), "B": (1, "R")}
    assert local_reschedule(inst, sched, "X", 0) == (sched, [])
    assert local_reschedule(inst, sched, "L", 0) is None


def test_sa_larger_instance() -> None:
    rng = random.Random(1)
    courses = [
        Course(f"C{i}", f"L{i % 4}", rng.randint(10, 40), (f"G{i % 3}",), (rng.randrange(12),))
        for i in range(12)
    ]
    rooms = [Room("R1", 50), Room("R2", 45), Room("R3", 40)]
    inst = TimetableInstance(courses, rooms, num_slots=12, slots_per_day=4)

    init = solve_backtracking(inst)
    assert init is not None

    sched, pen = simulated_annealing_kempe(inst, init, max_iter=3000, seed=7)
    assert pen <= total_soft_penalty(inst, init)
    assert pen == total_soft_penalty(inst, sched)

    for cid, (s, rid) in sched.items():
        c = inst.course_map[cid]
        assert s not in c.unavailable_slots
        assert c.size <= inst.room_map[rid].capacity
        for other in inst.adj[cid]:
            assert sched[other][0] != s

    empty_inst = TimetableInstance([], [Room("R", 1)], num_slots=2)
    assert simulated_annealing_kempe(empty_inst, {}) == ({}, 0)
