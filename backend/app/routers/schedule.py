import re
from io import BytesIO
from fastapi import UploadFile, File
from fastapi.responses import StreamingResponse
import openpyxl
from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from typing import Any
from fastapi import Body
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference
from openpyxl.worksheet.page import PageMargins
from timetabler_core import (
    Course,
    Room,
    TimetableInstance,
    branch_and_price_slots,
    check_move_conflict,
    column_generation_lp,
    evaluate_robustness_and_fairness,
    local_reschedule,
    simulated_annealing_kempe,
    simulated_annealing_robust_fair,
    solve_backtracking,
)
from ..schemas import (
    BoundsRequest,
    ConflictCheckRequest,
    RescheduleRequest,
    RobustSolveRequest,
    SolveRequest,
)
from ..services.ical_export import export_to_ical

router = APIRouter()

# Cache phiên làm việc hiện tại (trong thực tế lưu PostgreSQL / Redis)
_CURRENT_INSTANCE: TimetableInstance | None = None


def _build_instance(
    courses: list[Any], rooms: list[Any], num_slots: int, slots_per_day: int
) -> TimetableInstance:
    return TimetableInstance(
        courses=[Course(c.id, c.lecturer, c.size, tuple(c.groups)) for c in courses],
        rooms=[Room(r.id, r.capacity) for r in rooms],
        num_slots=num_slots,
        slots_per_day=slots_per_day,
    )


@router.post("/solve")
def solve_schedule(req: SolveRequest):
    global _CURRENT_INSTANCE
    inst = _build_instance(req.courses, req.rooms, req.num_slots, req.slots_per_day)
    errors = inst.validate()
    if errors:
        raise HTTPException(status_code=400, detail={"validation_errors": errors})

    init_sched = solve_backtracking(inst, time_limit=30.0)
    if init_sched is None:
        raise HTTPException(status_code=422, detail="Không tìm thấy lịch khả thi thỏa ràng buộc cứng.")

    opt_sched, penalty = simulated_annealing_kempe(inst, init_sched, max_iter=req.sa_iterations)
    metrics = evaluate_robustness_and_fairness(inst, opt_sched)
    _CURRENT_INSTANCE = inst
    return {"schedule": opt_sched, "soft_penalty": penalty, "metrics": metrics}


@router.post("/solve-robust")
def solve_robust_schedule(req: RobustSolveRequest):
    global _CURRENT_INSTANCE
    inst = _build_instance(req.courses, req.rooms, req.num_slots, req.slots_per_day)
    errors = inst.validate()
    if errors:
        raise HTTPException(status_code=400, detail={"validation_errors": errors})

    init_sched = solve_backtracking(inst, time_limit=30.0)
    if init_sched is None:
        raise HTTPException(status_code=422, detail="Không tìm thấy lịch khả thi thỏa ràng buộc cứng.")

    opt_sched, metrics = simulated_annealing_robust_fair(
        inst,
        init_sched,
        max_iter=req.sa_iterations,
        w_soft=req.w_soft,
        w_fair=req.w_fair,
        w_robust=req.w_robust,
        default_prob=req.default_busy_prob,
    )
    cg_res = column_generation_lp(inst, max_iters=25, time_limit=2.0)
    _CURRENT_INSTANCE = inst
    return {
        "schedule": opt_sched,
        "soft_penalty": metrics["total_soft_penalty"],
        "metrics": metrics,
        "cg_lp_bound": cg_res["lp_value"],
        "num_columns": cg_res["num_columns"],
    }


@router.post("/bounds")
def compute_bounds(req: BoundsRequest):
    inst = _build_instance(req.courses, req.rooms, req.num_slots, req.slots_per_day)
    return branch_and_price_slots(inst, max_nodes=15, time_limit=4.0)


@router.post("/check-conflict")
def check_conflict(req: ConflictCheckRequest):
    inst = (
        _build_instance(req.courses, req.rooms, req.num_slots, req.slots_per_day)
        if req.courses is not None and req.rooms is not None
        else _CURRENT_INSTANCE
    )
    if inst is None:
        raise HTTPException(status_code=400, detail="Chưa có dữ liệu lịch hiện hành.")
    errors = check_move_conflict(
        inst, req.schedule, req.course_id, req.target_slot, req.target_room
    )
    return {"valid": len(errors) == 0, "errors": errors}


@router.post("/reschedule")
def reschedule_lecturer(req: RescheduleRequest):
    inst = (
        _build_instance(req.courses, req.rooms, req.num_slots, req.slots_per_day)
        if req.courses is not None and req.rooms is not None
        else _CURRENT_INSTANCE
    )
    if inst is None:
        raise HTTPException(status_code=400, detail="Chưa có dữ liệu lịch hiện hành.")
    res = local_reschedule(inst, req.schedule, req.lecturer_id, req.busy_slot)
    if res is None:
        raise HTTPException(status_code=422, detail="Không thể xếp lại cục bộ chỉ với 1 bước dịch chuyển.")
    new_sched, changed = res
    return {"schedule": new_sched, "changed_courses": changed}


@router.post("/export/ical", response_class=PlainTextResponse)
def export_ical(schedule: dict[str, tuple[int, str]]):
    return export_to_ical(schedule)
@router.get("/template/excel")
def download_excel_template():
    wb = openpyxl.Workbook()
    ws_courses = wb.active
    ws_courses.title = "Courses"
    ws_courses.append(["id", "lecturer", "size", "groups"])
    ws_courses.append(["CS101", "GV_An", 45, "K68-CNTT"])
    ws_courses.append(["PH101", "GV_Chi", 40, "K68-CNTT,K69-CNTT"])

    ws_rooms = wb.create_sheet("Rooms")
    ws_rooms.append(["id", "capacity"])
    ws_rooms.append(["P301", 60])
    ws_rooms.append(["P302", 45])

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=timetabler_template.xlsx"},
    )


import re

@router.post("/import/excel")
async def import_excel(file: UploadFile = File(...)):
    content = await file.read()
    wb = openpyxl.load_workbook(BytesIO(content), data_only=True)

    courses = []
    rooms = []

    # Trường hợp 1: File mẫu chuẩn 2 sheet ("Courses" và "Rooms")
    if "Courses" in wb.sheetnames or "Rooms" in wb.sheetnames:
        if "Courses" in wb.sheetnames:
            ws = wb["Courses"]
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row[0]:
                    continue
                groups_raw = str(row[3] or "")
                groups = [g.strip() for g in groups_raw.split(",") if g.strip()]
                courses.append({
                    "id": str(row[0]).strip(),
                    "lecturer": str(row[1] or "").strip(),
                    "size": int(row[2] or 0),
                    "groups": groups or ["Chung"],
                    "preference": str(row[4]).strip() if len(row) > 4 and row[4] else None,
                })

        if "Rooms" in wb.sheetnames:
            ws = wb["Rooms"]
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row[0]:
                    continue
                rooms.append({
                    "id": str(row[0]).strip(),
                    "capacity": int(row[1] or 0),
                })
        return {"courses": courses, "rooms": rooms}

    # Trường hợp 2: File VJU (sheet Du_lieu_Lop_hoc_phan + tùy chọn Tap_Phong_P)
    ws = wb["Du_lieu_Lop_hoc_phan"] if "Du_lieu_Lop_hoc_phan" in wb.sheetnames else wb.active
    headers = [str(cell or "").strip() for cell in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
    col_idx = {name: i for i, name in enumerate(headers)}

    def get_val(row, *names, default=""):
        for n in names:
            if n in col_idx and col_idx[n] < len(row) and row[col_idx[n]] is not None:
                return row[col_idx[n]]
        return default

    rooms_map = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        course_id = str(get_val(row, "Lớp học phần", "Mã học phần", "id")).strip()
        if not course_id:
            continue

        lecturer = str(get_val(row, "Tên giảng viên", "Mã GV", "lecturer", default="Chưa phân công")).strip()
        size = int(get_val(row, "Số SV", "size", default=0) or 0)
        preference = str(get_val(row, "Nguyện vọng GV", "preference", default="")).strip() or None

        # Ưu tiên đọc cột "Tập nhóm SV K(l)" nếu có, nếu không thì tách từ ngoặc đơn
        groups_col = str(get_val(row, "Tập nhóm SV K(l)", "groups", default="")).strip()
        if groups_col:
            groups = [g.strip() for g in re.split(r"[,+]", groups_col) if g.strip()]
        else:
            match = re.search(r"\(([^)]+)\)", course_id)
            if match:
                groups = [g.strip() for g in re.split(r"[,+]", match.group(1)) if g.strip()]
            else:
                dept = str(get_val(row, "Khoa / Chương trình", default="Chung")).strip()
                groups = [dept]

        courses.append({
            "id": course_id,
            "lecturer": lecturer,
            "size": size,
            "groups": groups,
            "preference": preference,
        })

        room_id = str(get_val(row, "Phòng học", "room")).strip()
        if room_id:
            cap = int(get_val(row, "Sức chứa", "capacity", default=0) or 0)
            rooms_map[room_id] = max(rooms_map.get(room_id, 0), cap)

    # Nếu có sheet Tap_Phong_P thì đọc trực tiếp danh sách phòng từ đó
    if "Tap_Phong_P" in wb.sheetnames:
        ws_r = wb["Tap_Phong_P"]
        r_headers = [str(c or "").strip() for c in next(ws_r.iter_rows(min_row=1, max_row=1, values_only=True))]
        r_idx = {name: i for i, name in enumerate(r_headers)}
        for row in ws_r.iter_rows(min_row=2, values_only=True):
            rid = str(row[r_idx["Phòng học"]]).strip() if "Phòng học" in r_idx and row[r_idx["Phòng học"]] else ""
            if rid:
                cap = int(row[r_idx["Sức chứa"]] or 0) if "Sức chứa" in r_idx else 0
                rooms_map[rid] = max(rooms_map.get(rid, 0), cap)

    rooms = [{"id": rid, "capacity": cap} for rid, cap in sorted(rooms_map.items())]
    return {"courses": courses, "rooms": rooms}
@router.post("/export/excel")
def export_schedule_excel(payload: dict[str, Any] = Body(...)):
    schedule = payload.get("schedule", {})
    courses = {c["id"]: c for c in payload.get("courses", [])}
    slots_per_day = int(payload.get("slots_per_day", 7))
    day_names = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]

    time_labels_map = {
        7: [
            "07:00 - 08:50", "09:00 - 10:50", "11:00 - 12:50",
            "13:00 - 14:50", "15:00 - 16:50", "17:00 - 18:50", "19:00 - 20:50",
        ],
        6: [
            "07:00 - 08:50", "09:00 - 10:50", "11:00 - 12:50",
            "13:00 - 14:50", "15:00 - 16:50", "17:00 - 18:50",
        ],
        4: ["07:00 - 08:50", "09:00 - 10:50", "13:00 - 14:50", "15:00 - 16:50"],
    }
    time_labels = time_labels_map.get(slots_per_day, [""] * slots_per_day)

    rows = []
    max_day_idx = 5  # Tối thiểu Thứ 2 -> Thứ 7
    grid_cells: dict[tuple[int, int], list[str]] = {}
    used_rooms: set[str] = set()
    used_lecturers: set[str] = set()

    for cid, val in schedule.items():
        if isinstance(val, dict):
            slot = int(val.get("slot", 0))
            room = str(val.get("room", "")).strip()
        else:
            slot, room = int(val[0]), str(val[1]).strip()

        day_idx = slot // slots_per_day
        period_idx = slot % slots_per_day
        max_day_idx = max(max_day_idx, day_idx)
        day_label = day_names[day_idx] if day_idx < len(day_names) else f"Ngày {day_idx + 1}"
        time_label = time_labels[period_idx] if period_idx < len(time_labels) else ""

        c = courses.get(cid, {})
        lecturer = str(c.get("lecturer", "")).strip()
        size = int(c.get("size", 0) or 0)
        groups_val = c.get("groups", [])
        groups_str = ", ".join(groups_val) if isinstance(groups_val, list) else str(groups_val)

        if room:
            used_rooms.add(room)
        if lecturer:
            used_lecturers.add(lecturer)

        notes = []
        if "online" in room.lower():
            notes.append("Online")
        if slots_per_day == 7 and period_idx == 6:
            notes.append("Ca tối")
        note_str = " | ".join(notes)

        rows.append((
            day_idx, period_idx, cid, lecturer, size, groups_str,
            day_label, f"Ca {period_idx + 1}", time_label, room, note_str,
        ))
        # Giữ gọn 1 dòng/lớp để không vượt giới hạn chiều cao 409pt của Excel
        grid_cells.setdefault((period_idx, day_idx), []).append(f"• {cid} [{room}]")

    rows.sort(key=lambda x: (x[0], x[1], x[2]))
    num_days = min(max_day_idx + 1, len(day_names))

    # Bảng màu Navy / Slate tinh gọn
    FONT_NAME = "Calibri"
    NAVY_DARK = "1B365D"
    NAVY_HDR = "244775"
    SLATE_SUB = "EBF1F6"
    ZEBRA = "F5F8FB"
    BORDER_LIGHT = "CBD5E1"
    TEXT_DARK = "0F172A"
    TEXT_MUTED = "475569"
    ONLINE_BG = "ECFDF5"
    ONLINE_FG = "065F46"
    EVENING_BG = "FEF3C7"
    EVENING_FG = "92400E"

    thin_side = Side(style="thin", color=BORDER_LIGHT)
    med_navy = Side(style="medium", color=NAVY_DARK)
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    hdr_border = Border(left=thin_side, right=thin_side, top=med_navy, bottom=med_navy)

    wb = openpyxl.Workbook()

    # ---------- SHEET 1: Lưới thời khóa biểu tuần ----------
    ws_grid = wb.active
    ws_grid.title = "Lich_Tuan"
    last_col_letter = get_column_letter(1 + num_days)

    ws_grid.merge_cells(f"A1:{last_col_letter}1")
    ws_grid["A1"] = "THỜI KHÓA BIỂU HỌC KỲ — DẠNG LƯỚI TUẦN"
    ws_grid["A1"].font = Font(name=FONT_NAME, size=15, bold=True, color="FFFFFF")
    ws_grid["A1"].fill = PatternFill("solid", fgColor=NAVY_DARK)
    ws_grid["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws_grid.row_dimensions[1].height = 34

    ws_grid.merge_cells(f"A2:{last_col_letter}2")
    ws_grid["A2"] = (
        f"Tổng số lớp: {len(rows)}  |  Số phòng sử dụng: {len(used_rooms)}  |  "
        f"Số giảng viên: {len(used_lecturers)}  |  Số ca/ngày: {slots_per_day}"
    )
    ws_grid["A2"].font = Font(name=FONT_NAME, size=10, italic=True, color=TEXT_MUTED)
    ws_grid["A2"].fill = PatternFill("solid", fgColor=SLATE_SUB)
    ws_grid["A2"].alignment = Alignment(horizontal="center", vertical="center")
    ws_grid.row_dimensions[2].height = 20

    hdr_ca = ws_grid.cell(row=3, column=1, value="Ca học")
    hdr_ca.font = Font(name=FONT_NAME, size=11, bold=True, color="FFFFFF")
    hdr_ca.fill = PatternFill("solid", fgColor=NAVY_HDR)
    hdr_ca.alignment = Alignment(horizontal="center", vertical="center")
    hdr_ca.border = hdr_border
    ws_grid.column_dimensions["A"].width = 16

    for d in range(num_days):
        cell = ws_grid.cell(row=3, column=d + 2, value=day_names[d])
        cell.font = Font(name=FONT_NAME, size=11, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=NAVY_HDR)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = hdr_border
        ws_grid.column_dimensions[get_column_letter(d + 2)].width = 36
    ws_grid.row_dimensions[3].height = 26

    for p in range(slots_per_day):
        r_idx = 4 + p
        t_lbl = time_labels[p] if p < len(time_labels) else ""
        is_evening = (slots_per_day == 7 and p == 6)
        ca_text = f"Ca {p + 1}" + (f"\n{t_lbl}" if t_lbl else "") + ("\n(Ca tối)" if is_evening else "")

        c_lbl = ws_grid.cell(row=r_idx, column=1, value=ca_text)
        c_lbl.font = Font(name=FONT_NAME, size=10, bold=True, color=EVENING_FG if is_evening else NAVY_DARK)
        c_lbl.fill = PatternFill("solid", fgColor=EVENING_BG if is_evening else SLATE_SUB)
        c_lbl.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c_lbl.border = cell_border

        max_lines = 3
        for d in range(num_days):
            items = grid_cells.get((p, d), [])
            text = "\n".join(items)
            est_lines = sum(max(1, (len(ln) + 35) // 36) for ln in items)
            max_lines = max(max_lines, est_lines)

            cell = ws_grid.cell(row=r_idx, column=d + 2, value=text)
            cell.font = Font(name=FONT_NAME, size=8.5, color=TEXT_DARK)
            bg = EVENING_BG if (is_evening and items) else ("FFFFFF" if p % 2 == 0 else ZEBRA)
            cell.fill = PatternFill("solid", fgColor=bg)
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            cell.border = cell_border

        ws_grid.row_dimensions[r_idx].height = min(409, max(44, max_lines * 12 + 10))

    ws_grid.freeze_panes = "B4"
    ws_grid.page_setup.orientation = ws_grid.ORIENTATION_LANDSCAPE
    ws_grid.page_setup.paperSize = ws_grid.PAPERSIZE_A4
    ws_grid.sheet_properties.pageSetUpPr.fitToPage = True
    ws_grid.page_setup.fitToWidth = 1
    ws_grid.page_setup.fitToHeight = 0
    ws_grid.page_margins = PageMargins(left=0.25, right=0.25, top=0.35, bottom=0.35)
    ws_grid.print_title_rows = "1:3"

    # ---------- SHEET 2: Danh sách chi tiết ----------
    ws_list = wb.create_sheet("Danh_Sach_Lop")
    headers = [
        "STT", "Mã lớp học phần", "Giảng viên", "Sĩ số",
        "Nhóm SV", "Thứ", "Ca", "Khung giờ", "Phòng học", "Ghi chú",
    ]
    last_l_col = get_column_letter(len(headers))

    ws_list.merge_cells(f"A1:{last_l_col}1")
    ws_list["A1"] = "DANH SÁCH CHI TIẾT THỜI KHÓA BIỂU"
    ws_list["A1"].font = Font(name=FONT_NAME, size=15, bold=True, color="FFFFFF")
    ws_list["A1"].fill = PatternFill("solid", fgColor=NAVY_DARK)
    ws_list["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws_list.row_dimensions[1].height = 34

    ws_list.merge_cells(f"A2:{last_l_col}2")
    ws_list["A2"] = f"Tổng số: {len(rows)} lớp học phần  |  Sắp xếp theo Thứ → Ca → Mã lớp"
    ws_list["A2"].font = Font(name=FONT_NAME, size=10, italic=True, color=TEXT_MUTED)
    ws_list["A2"].fill = PatternFill("solid", fgColor=SLATE_SUB)
    ws_list["A2"].alignment = Alignment(horizontal="center", vertical="center")
    ws_list.row_dimensions[2].height = 20
    ws_list.row_dimensions[3].height = 8

    for col_i, h in enumerate(headers, start=1):
        cell = ws_list.cell(row=4, column=col_i, value=h)
        cell.font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=NAVY_HDR)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = hdr_border
    ws_list.row_dimensions[4].height = 28

    col_max_len = [len(h) for h in headers]
    for idx, r in enumerate(rows, start=1):
        excel_r = 4 + idx
        vals = [idx, r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10]]
        row_fill = PatternFill("solid", fgColor="FFFFFF" if idx % 2 == 1 else ZEBRA)
        is_online = "Online" in r[10]
        is_evening = "Ca tối" in r[10]

        max_wrap_lines = 1
        for col_i, val in enumerate(vals, start=1):
            cell = ws_list.cell(row=excel_r, column=col_i, value=val)
            cell.font = Font(name=FONT_NAME, size=10, bold=(col_i == 2), color=TEXT_DARK)
            cell.fill = row_fill
            cell.border = cell_border
            cell.alignment = Alignment(
                horizontal="center" if col_i in (1, 4, 6, 7, 8, 9, 10) else "left",
                vertical="center",
                wrap_text=True,
            )
            if col_i == 4:
                cell.number_format = "#,##0"
            if col_i == 9 and is_online:
                cell.fill = PatternFill("solid", fgColor=ONLINE_BG)
                cell.font = Font(name=FONT_NAME, size=10, bold=True, color=ONLINE_FG)
            if col_i in (7, 10) and is_evening:
                cell.fill = PatternFill("solid", fgColor=EVENING_BG)
                cell.font = Font(name=FONT_NAME, size=10, bold=True, color=EVENING_FG)

            s_len = len(str(val or ""))
            col_max_len[col_i - 1] = max(col_max_len[col_i - 1], s_len)
            if col_i == 5 and s_len > 36:
                max_wrap_lines = max(max_wrap_lines, (s_len + 35) // 36)

        ws_list.row_dimensions[excel_r].height = max(21, max_wrap_lines * 15 + 6)

    min_widths = [6, 22, 26, 9, 28, 10, 8, 16, 17, 14]
    max_widths = [8, 40, 38, 12, 40, 13, 10, 18, 22, 18]
    for col_i, length in enumerate(col_max_len, start=1):
        w = max(min_widths[col_i - 1], min(max_widths[col_i - 1], length * 1.18 + 3.5))
        ws_list.column_dimensions[get_column_letter(col_i)].width = round(w, 1)

    last_data_row = 4 + len(rows)
    if rows:
        ws_list.auto_filter.ref = f"A4:{last_l_col}{last_data_row}"
    ws_list.freeze_panes = "A5"
    ws_list.page_setup.orientation = ws_list.ORIENTATION_LANDSCAPE
    ws_list.page_setup.paperSize = ws_list.PAPERSIZE_A4
    ws_list.sheet_properties.pageSetUpPr.fitToPage = True
    ws_list.page_setup.fitToWidth = 1
    ws_list.page_setup.fitToHeight = 0
    ws_list.page_margins = PageMargins(left=0.25, right=0.25, top=0.35, bottom=0.35)
    ws_list.print_title_rows = "1:4"

    # ---------- SHEET 3: Thống kê tổng quan ----------
    ws_stat = wb.create_sheet("Thong_Ke")
    ws_stat.merge_cells("A1:K1")
    ws_stat["A1"] = "BÁO CÁO THỐNG KÊ THỜI KHÓA BIỂU"
    ws_stat["A1"].font = Font(name=FONT_NAME, size=15, bold=True, color="FFFFFF")
    ws_stat["A1"].fill = PatternFill("solid", fgColor=NAVY_DARK)
    ws_stat["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws_stat.row_dimensions[1].height = 34

    if rows:
        kpis = [
            ("Tổng số lớp học phần", f"=COUNTA(Danh_Sach_Lop!B5:B{last_data_row})"),
            ("Số phòng học sử dụng", len(used_rooms)),
            ("Số giảng viên giảng dạy", len(used_lecturers)),
            ("Tổng lượt sinh viên", f"=SUM(Danh_Sach_Lop!D5:D{last_data_row})"),
            ("Sĩ số trung bình / lớp", f"=ROUND(AVERAGE(Danh_Sach_Lop!D5:D{last_data_row}),1)"),
            ("Số lớp học Online", f'=COUNTIF(Danh_Sach_Lop!J5:J{last_data_row},"*Online*")'),
            ("Số lớp học Ca tối", f'=COUNTIF(Danh_Sach_Lop!J5:J{last_data_row},"*Ca tối*")'),
        ]
    else:
        kpis = [("Tổng số lớp học phần", 0)]

    for ci, txt in [(1, "Chỉ tiêu"), (2, "Giá trị")]:
        c = ws_stat.cell(row=3, column=ci, value=txt)
        c.font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY_HDR)
        c.alignment = Alignment(horizontal="center" if ci == 2 else "left", vertical="center")
        c.border = hdr_border
    ws_stat.row_dimensions[3].height = 24

    for i, (label, formula) in enumerate(kpis, start=4):
        c1 = ws_stat.cell(row=i, column=1, value=label)
        c2 = ws_stat.cell(row=i, column=2, value=formula)
        c1.font = Font(name=FONT_NAME, size=10, color=TEXT_DARK)
        c2.font = Font(name=FONT_NAME, size=11, bold=True, color=NAVY_DARK)
        c1.fill = PatternFill("solid", fgColor="FFFFFF" if i % 2 == 0 else ZEBRA)
        c2.fill = PatternFill("solid", fgColor="FFFFFF" if i % 2 == 0 else ZEBRA)
        c2.alignment = Alignment(horizontal="center", vertical="center")
        c2.number_format = "#,##0.0" if "trung bình" in label else "#,##0"
        c1.border = cell_border
        c2.border = cell_border
        ws_stat.row_dimensions[i].height = 21

    # Phân bổ theo Thứ
    start_day_row = 12
    for ci, txt in [(1, "Thứ"), (2, "Số lớp")]:
        c = ws_stat.cell(row=start_day_row, column=ci, value=txt)
        c.font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY_HDR)
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = hdr_border

    for d in range(num_days):
        rr = start_day_row + 1 + d
        c1 = ws_stat.cell(row=rr, column=1, value=day_names[d])
        c2 = ws_stat.cell(
            row=rr, column=2,
            value=f"=COUNTIF(Danh_Sach_Lop!$F$5:$F${last_data_row},A{rr})" if rows else 0,
        )
        c1.font = Font(name=FONT_NAME, size=10, color=TEXT_DARK)
        c2.font = Font(name=FONT_NAME, size=10, bold=True, color=NAVY_DARK)
        c1.alignment = Alignment(horizontal="center", vertical="center")
        c2.alignment = Alignment(horizontal="center", vertical="center")
        c1.fill = PatternFill("solid", fgColor="FFFFFF" if d % 2 == 0 else ZEBRA)
        c2.fill = PatternFill("solid", fgColor="FFFFFF" if d % 2 == 0 else ZEBRA)
        c1.border = cell_border
        c2.border = cell_border

    chart_day = BarChart()
    chart_day.type = "col"
    chart_day.style = 10
    chart_day.title = "Số lớp học phần theo Thứ"
    chart_day.y_axis.title = "Số lớp"
    chart_day.add_data(
        Reference(ws_stat, min_col=2, min_row=start_day_row, max_row=start_day_row + num_days),
        titles_from_data=True,
    )
    chart_day.set_categories(
        Reference(ws_stat, min_col=1, min_row=start_day_row + 1, max_row=start_day_row + num_days)
    )
    chart_day.legend = None
    chart_day.series[0].graphicalProperties.solidFill = NAVY_HDR
    chart_day.width = 14
    chart_day.height = 8
    ws_stat.add_chart(chart_day, "D3")

    # Phân bổ theo Ca
    start_ca_row = start_day_row + num_days + 3
    for ci, txt in [(1, "Ca học"), (2, "Số lớp")]:
        c = ws_stat.cell(row=start_ca_row, column=ci, value=txt)
        c.font = Font(name=FONT_NAME, size=10.5, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY_HDR)
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = hdr_border

    for p in range(slots_per_day):
        rr = start_ca_row + 1 + p
        c1 = ws_stat.cell(row=rr, column=1, value=f"Ca {p + 1}")
        c2 = ws_stat.cell(
            row=rr, column=2,
            value=f"=COUNTIF(Danh_Sach_Lop!$G$5:$G${last_data_row},A{rr})" if rows else 0,
        )
        c1.font = Font(name=FONT_NAME, size=10, color=TEXT_DARK)
        c2.font = Font(name=FONT_NAME, size=10, bold=True, color=NAVY_DARK)
        c1.alignment = Alignment(horizontal="center", vertical="center")
        c2.alignment = Alignment(horizontal="center", vertical="center")
        c1.fill = PatternFill("solid", fgColor="FFFFFF" if p % 2 == 0 else ZEBRA)
        c2.fill = PatternFill("solid", fgColor="FFFFFF" if p % 2 == 0 else ZEBRA)
        c1.border = cell_border
        c2.border = cell_border

    chart_ca = BarChart()
    chart_ca.type = "col"
    chart_ca.style = 10
    chart_ca.title = "Số lớp học phần theo Ca"
    chart_ca.y_axis.title = "Số lớp"
    chart_ca.add_data(
        Reference(ws_stat, min_col=2, min_row=start_ca_row, max_row=start_ca_row + slots_per_day),
        titles_from_data=True,
    )
    chart_ca.set_categories(
        Reference(ws_stat, min_col=1, min_row=start_ca_row + 1, max_row=start_ca_row + slots_per_day)
    )
    chart_ca.legend = None
    chart_ca.series[0].graphicalProperties.solidFill = "2D6A9F"
    chart_ca.width = 14
    chart_ca.height = 8
    ws_stat.add_chart(chart_ca, "D20")

    ws_stat.column_dimensions["A"].width = 27
    ws_stat.column_dimensions["B"].width = 14
    ws_stat.column_dimensions["C"].width = 4
    ws_stat.page_setup.orientation = ws_stat.ORIENTATION_LANDSCAPE
    ws_stat.page_setup.paperSize = ws_stat.PAPERSIZE_A4
    ws_stat.sheet_properties.pageSetUpPr.fitToPage = True
    ws_stat.page_setup.fitToWidth = 1
    ws_stat.page_setup.fitToHeight = 1

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=thoi_khoa_bieu.xlsx"},
    )