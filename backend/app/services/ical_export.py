from datetime import datetime, timedelta
from icalendar import Calendar, Event


def export_to_ical(schedule: dict[str, tuple[int, str]], slots_per_day: int = 6) -> str:
    """F5: Xuất thời khóa biểu ra định dạng iCalendar (.ics chuẩn RFC 5545)."""
    cal = Calendar()
    cal.add("prodid", "-//TimeTabler VJU//VN")
    cal.add("version", "2.0")

    base_monday = datetime(2026, 9, 7, 7, 0, 0)
    for course_id, (slot, room_id) in schedule.items():
        day, period = divmod(slot, slots_per_day)
        start = base_monday + timedelta(days=day, hours=period * 2)
        end = start + timedelta(hours=2)

        ev = Event()
        ev.add("summary", f"Lớp {course_id}")
        ev.add("location", f"Phòng {room_id}")
        ev.add("dtstart", start)
        ev.add("dtend", end)
        cal.add_component(ev)

    return cal.to_ical().decode("utf-8")