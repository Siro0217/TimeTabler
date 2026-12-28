from openpyxl import Workbook, load_workbook
from typing import Any


def export_schedule_excel(schedule: dict[str, tuple[int, str]], out_path: str) -> None:
    """F5: Xuất thời khóa biểu ra tệp Excel."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Timetable"
    ws.append(["Course ID", "Timeslot", "Room"])
    for cid, (slot, room) in sorted(schedule.items()):
        ws.append([cid, slot, room])
    wb.save(out_path)