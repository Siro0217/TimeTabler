from timetabler_core import (
    Course,
    Room,
    TimetableInstance,
    branch_and_price_slots,
    column_generation_lp,
    evaluate_robustness_and_fairness,
    lecturer_schedule_columns,
    local_reschedule,
    simulated_annealing_robust_fair,
    solve_backtracking,
)


def test_column_generation_tighter_than_assignment_lp() -> None:
    # 5 lớp sĩ số 80, chỉ 1 phòng 100 chỗ (+2 phòng 30 chỗ), 4 ca -> vô nghiệm!
    # Cận LP dạng gán chuẩn = 2.0, nhưng sinh cột / chuồng bồ câu cho >= 5.0 > 4
    courses = [Course(f"C{i}", f"GV{i}", 80, ()) for i in range(5)]
    rooms = [Room("Big", 100), Room("S1", 30), Room("S2", 30)]
    inst = TimetableInstance(courses, rooms, num_slots=4, slots_per_day=2)

    # Thêm 1 cạnh xung đột để lp_assign_bound = 2.0
    courses_e = [
        Course("C0", "GV0", 80, ("K1",)),
        Course("C1", "GV1", 80, ("K1",)),
        Course("C2", "GV2", 80, ()),
        Course("C3", "GV3", 80, ()),
        Course("C4", "GV4", 80, ()),
    ]
    inst_e = TimetableInstance(courses_e, rooms, num_slots=4, slots_per_day=2)
    bp = branch_and_price_slots(inst_e, max_nodes=15, time_limit=5.0)
    assert bp["lp_assign_bound"] == 2.0
    assert bp["cg_lp_bound"] >= 5.0
    assert bp["cg_lp_bound"] > bp["clique_bound"]
    assert bp["certifies_infeasible"] is True
    assert inst.num_slots == 4


def test_column_generation_and_branch_and_price_feasible() -> None:
    # Đồ thị chu trình C5 có ω = 2 nhưng χ = 3 -> Branch-and-Price / CG chứng nhận >= 2.5 -> LB = 3
    courses = [
        Course("C0", "L0", 20, ("G0", "G4")),
        Course("C1", "L1", 20, ("G0", "G1")),
        Course("C2", "L2", 20, ("G1", "G2")),
        Course("C3", "L3", 20, ("G2", "G3")),
        Course("C4", "L4", 20, ("G3", "G4")),
    ]
    rooms = [Room("R1", 40), Room("R2", 40), Room("R3", 40)]
    inst = TimetableInstance(courses, rooms, num_slots=5, slots_per_day=5)

    cg = column_generation_lp(inst, max_iters=30, time_limit=5.0)
    assert cg["feasible"] is True
    assert cg["lp_value"] >= 2.0 - 1e-4

    bp = branch_and_price_slots(inst, max_nodes=20, time_limit=5.0)
    assert bp["bp_lb"] >= 2.0
    assert bp["bp_ub"] >= bp["bp_lb"]

    cols = lecturer_schedule_columns(inst, "L0", max_cols=10)
    assert len(cols) >= 1
    assert cols[0]["cost"] == 0


def test_robust_fair_sa_and_single_move_reschedule() -> None:
    courses = [
        Course("C1", "GV1", 30, ("K1",)),
        Course("C2", "GV1", 30, ("K2",)),
        Course("C3", "GV1", 30, ("K3",)),
        Course("C4", "GV1", 30, ("K4",)),
        Course("C5", "GV2", 25, ("K1",)),
        Course("C6", "GV2", 50, ("K2",)),
        Course("C7", "GV3", 20, ("K3",)),
        Course("C8", "GV3", 45, ("K4",)),
    ]
    rooms = [Room("P1", 60), Room("P2", 40), Room("P3", 35)]
    inst = TimetableInstance(courses, rooms, num_slots=12, slots_per_day=4)

    init = solve_backtracking(inst, time_limit=5.0)
    assert init is not None

    m_init = evaluate_robustness_and_fairness(inst, init)
    opt_sched, m_opt = simulated_annealing_robust_fair(
        inst, init, max_iter=1000, seed=42
    )
    assert len(opt_sched) == len(courses)
    assert m_opt["total_soft_penalty"] <= m_init["total_soft_penalty"]
    assert 0.0 < m_opt["jain_fairness"] <= 1.0
    assert m_opt["expected_disruption"] >= 0.0

    # Ràng buộc cứng bảo toàn 100%
    used_sr = set()
    for cid, (s, r) in opt_sched.items():
        assert inst.course_map[cid].size <= inst.room_map[r].capacity
        assert (s, r) not in used_sr
        used_sr.add((s, r))
        for other in inst.adj[cid]:
            assert opt_sched[other][0] != s

    # Cải tiến F4 giữ phòng: khi có phòng trống đủ chỗ ở ca đích, chỉ đổi đúng 1 lớp
    sched_simple = {"C1": (0, "P2"), "C5": (1, "P3"), "C6": (1, "P1")}
    inst_small = TimetableInstance(
        [Course("C1", "GV1", 30, ()), Course("C5", "GV2", 25, ()), Course("C6", "GV2", 50, ())],
        rooms,
        num_slots=2,
        slots_per_day=2,
    )
    res = local_reschedule(inst_small, sched_simple, "GV1", 0)
    assert res is not None
    new_s, changed = res
    assert changed == ["C1"]
    assert new_s["C5"] == sched_simple["C5"]
    assert new_s["C6"] == sched_simple["C6"]


def test_local_reschedule_hall_fallback() -> None:
    # Ca 0 có C_big(50) ngồi R_big(60); ca 1 có C_small(25) ngồi R_big(60), phòng trống R_small(30) < 50
    # -> free_rooms rỗng, phải dùng nhánh assign_rooms_for_slot đổi C_small sang R_small
    rooms = [Room("R_big", 60), Room("R_small", 30)]
    courses = [Course("C_big", "GV1", 50, ()), Course("C_small", "GV2", 25, ())]
    inst = TimetableInstance(courses, rooms, num_slots=2, slots_per_day=2)
    sched = {"C_big": (0, "R_big"), "C_small": (1, "R_big")}

    res = local_reschedule(inst, sched, "GV1", 0)
    assert res is not None
    new_s, changed = res
    assert new_s["C_big"] == (1, "R_big")
    assert new_s["C_small"] == (1, "R_small")
    assert set(changed) == {"C_big", "C_small"}


def test_extensions_edge_cases() -> None:
    # Instance rỗng
    empty_inst = TimetableInstance([], [Room("R1", 50)], num_slots=2)
    cg_empty = column_generation_lp(empty_inst)
    assert cg_empty["feasible"] is True
    assert cg_empty["lp_value"] == 0.0
    rf_sched, rf_metrics = simulated_annealing_robust_fair(empty_inst, {})
    assert rf_sched == {}
    assert rf_metrics["jain_fairness"] == 1.0
    assert lecturer_schedule_columns(empty_inst, "NO_SUCH_LEC") == []

    # Lớp vượt sức chứa mọi phòng -> infeasible
    infeas_inst = TimetableInstance([Course("Big", "GV1", 100, ())], [Room("R1", 40)], num_slots=2)
    cg_infeas = column_generation_lp(infeas_inst)
    assert cg_infeas["feasible"] is False

    # Truyền busy_probs tùy biến
    c_inst = TimetableInstance(
        [Course("C1", "GV1", 20, ()), Course("C2", "GV2", 20, ())],
        [Room("R1", 40), Room("R2", 40)],
        num_slots=4,
        slots_per_day=2,
    )
    init = {"C1": (0, "R1"), "C2": (1, "R1")}
    _, m = simulated_annealing_robust_fair(
        c_inst, init, max_iter=50, seed=1, busy_probs={("GV1", 0): 0.2}
    )
    assert m["expected_disruption"] >= 0.0
    assert m["total_soft_penalty"] >= 0

