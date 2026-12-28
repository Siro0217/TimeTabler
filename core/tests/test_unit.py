from timetabler_core import (
    Course,
    Room,
    TimetableInstance,
    assign_rooms_for_slot,
    dsatur_coloring,
    welsh_powell_coloring,
    find_large_clique,
    solve_backtracking,
    simulated_annealing_kempe,
    check_move_conflict,
    local_reschedule,
)


def make_sample_instance() -> TimetableInstance:
    courses = [
        Course("C1", "GV1", 40, ("K68",)),
        Course("C2", "GV1", 30, ("K69",)),
        Course("C3", "GV2", 50, ("K68",)),
        Course("C4", "GV3", 25, ("K69",)),
    ]
    rooms = [Room("R101", 50), Room("R102", 35)]
    return TimetableInstance(courses, rooms, num_slots=6, slots_per_day=3)


def test_validation_and_space():
    inst = make_sample_instance()
    assert inst.validate() == []
    assert inst.search_space_log10() > 0


def test_coloring_bounds():
    inst = make_sample_instance()
    c_dsat = dsatur_coloring(inst)
    c_wp = welsh_powell_coloring(inst)
    clique = find_large_clique(inst)
    max_deg = max(len(v) for v in inst.adj.values())
    assert len(set(c_dsat.values())) <= max_deg + 1
    assert len(set(c_wp.values())) <= max_deg + 1
    assert len(set(c_dsat.values())) >= len(clique)


def test_backtracking_sa_and_reschedule():
    inst = make_sample_instance()
    sched = solve_backtracking(inst)
    assert sched is not None
    assert len(sched) == 4

    opt_sched, pen = simulated_annealing_kempe(inst, sched, max_iter=200, seed=42)
    assert len(opt_sched) == 4
    assert pen >= 0

    # Kiểm tra xung đột kéo-thả F3
    c1_slot, c1_room = opt_sched["C1"]
    assert check_move_conflict(inst, opt_sched, "C1", c1_slot, c1_room) == []

    # Kiểm tra xếp lại cục bộ F4
    res = local_reschedule(inst, opt_sched, "GV1", c1_slot)
    assert res is not None
    new_sched, changed = res
    assert new_sched["C1"][0] != c1_slot
    assert "C1" in changed