import React, { useState } from "react";
import { checkMoveConflict, CourseIn, RoomIn, ScheduleMap } from "../api/client";

interface Props {
  schedule: ScheduleMap;
  courses: CourseIn[];
  rooms: RoomIn[];
  days: number;
  slotsPerDay: number;
  onUpdate: (next: ScheduleMap) => void;
}

const DAY_LABELS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"];

export const ScheduleGrid: React.FC<Props> = ({
  schedule,
  courses,
  rooms,
  days,
  slotsPerDay,
  onUpdate,
}) => {
  const [status, setStatus] = useState<{ ok: boolean; msg: string } | null>(null);
  const [draggedCourse, setDraggedCourse] = useState<string | null>(null);
  const [filterType, setFilterType] = useState<"all" | "lecturer" | "room" | "group">("all");
  const [filterValue, setFilterValue] = useState<string>("");

  const courseMap = new Map(courses.map((c) => [c.id, c]));
  const lecturers = Array.from(new Set(courses.map((c) => c.lecturer)));
  const groups = Array.from(new Set(courses.flatMap((c) => c.groups)));

  const handleDropOnSlot = async (targetSlot: number) => {
    if (!draggedCourse) return;
    const current = schedule[draggedCourse];
    if (!current) return;

    const currentRoom = current[1];
    // Tìm phòng trống phù hợp trong ca đích, ưu tiên giữ nguyên phòng cũ
    const occupiedRooms = new Set(
      Object.entries(schedule)
        .filter(([cid, [s]]) => cid !== draggedCourse && s === targetSlot)
        .map(([, [, r]]) => r)
    );
    const courseSize = courseMap.get(draggedCourse)?.size ?? 0;
    const candidateRoom =
      !occupiedRooms.has(currentRoom)
        ? currentRoom
        : rooms.find((r) => !occupiedRooms.has(r.id) && r.capacity >= courseSize)?.id ?? currentRoom;

    const t0 = performance.now();
    const res = await checkMoveConflict(
      schedule,
      draggedCourse,
      targetSlot,
      candidateRoom,
      courses,
      rooms,
      days * slotsPerDay,
      slotsPerDay
    );
    const dt = (performance.now() - t0).toFixed(1);

    if (!res.valid) {
      setStatus({ ok: false, msg: `Xung đột (${dt} ms): ${res.errors.join(" | ")}` });
    } else {
      setStatus({
        ok: true,
        msg: `Đã chuyển ${draggedCourse} sang Ca ${targetSlot} – Phòng ${candidateRoom} (${dt} ms)`,
      });
      onUpdate({ ...schedule, [draggedCourse]: [targetSlot, candidateRoom] });
    }
    setDraggedCourse(null);
  };

  const matchesFilter = (courseId: string, roomId: string): boolean => {
    if (filterType === "all" || !filterValue) return true;
    const c = courseMap.get(courseId);
    if (!c) return false;
    if (filterType === "lecturer") return c.lecturer === filterValue;
    if (filterType === "room") return roomId === filterValue;
    if (filterType === "group") return c.groups.includes(filterValue);
    return true;
  };

  return (
    <div>
      {/* Bộ lọc chế độ xem (F3) */}
      <div style={{ display: "flex", gap: 12, marginBottom: 12, alignItems: "center", flexWrap: "wrap" }}>
        <label style={{ fontWeight: 600 }}>Xem theo:</label>
        <select
          value={filterType}
          onChange={(e) => {
            setFilterType(e.target.value as "all" | "lecturer" | "room" | "group");
            setFilterValue("");
          }}
          style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #cbd5e1" }}
        >
          <option value="all">Toàn trường</option>
          <option value="lecturer">Giảng viên</option>
          <option value="room">Phòng học</option>
          <option value="group">Lớp sinh viên</option>
        </select>

        {filterType !== "all" && (
          <select
            value={filterValue}
            onChange={(e) => setFilterValue(e.target.value)}
            style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #cbd5e1" }}
          >
            <option value="">-- Tất cả --</option>
            {filterType === "lecturer" && lecturers.map((l) => <option key={l} value={l}>{l}</option>)}
            {filterType === "room" && rooms.map((r) => <option key={r.id} value={r.id}>{r.id}</option>)}
            {filterType === "group" && groups.map((g) => <option key={g} value={g}>{g}</option>)}
          </select>
        )}
      </div>

      {/* Thông báo kiểm tra xung đột tức thời (< 100ms) */}
      {status && (
        <div
          style={{
            padding: "10px 14px",
            marginBottom: 12,
            borderRadius: 8,
            background: status.ok ? "#e0f2fe" : "#fee2e2",
            color: status.ok ? "#0369a1" : "#b91c1c",
            border: `1px solid ${status.ok ? "#7dd3fc" : "#fca5a5"}`,
          }}
        >
          {status.msg}
        </div>
      )}

      {/* Bảng thời khóa biểu kéo-thả */}
      <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", background: "#fff" }}>
          <thead>
            <tr style={{ background: "#f1f5f9" }}>
              <th style={{ border: "1px solid #cbd5e1", padding: 10, width: 80 }}>Ca / Thứ</th>
              {Array.from({ length: days }).map((_, d) => (
                <th key={d} style={{ border: "1px solid #cbd5e1", padding: 10 }}>
                  {DAY_LABELS[d] ?? `Ngày ${d + 1}`}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Array.from({ length: slotsPerDay }).map((_, p) => (
              <tr key={p}>
                <td
                  style={{
                    border: "1px solid #cbd5e1",
                    padding: 10,
                    fontWeight: 600,
                    textAlign: "center",
                    background: "#f8fafc",
                  }}
                >
                  Ca {p + 1}
                </td>
                {Array.from({ length: days }).map((_, d) => {
                  const slotIdx = d * slotsPerDay + p;
                  const items = Object.entries(schedule).filter(
                    ([cid, [s, r]]) => s === slotIdx && matchesFilter(cid, r)
                  );
                  return (
                    <td
                      key={slotIdx}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={() => handleDropOnSlot(slotIdx)}
                      style={{
                        border: "1px solid #cbd5e1",
                        padding: 8,
                        verticalAlign: "top",
                        minHeight: 72,
                        height: 80,
                        background: draggedCourse ? "#f8fafc" : "#fff",
                      }}
                    >
                      {items.map(([cid, [, rid]]) => {
                        const c = courseMap.get(cid);
                        return (
                          <div
                            key={cid}
                            draggable
                            onDragStart={() => setDraggedCourse(cid)}
                            onDragEnd={() => setDraggedCourse(null)}
                            style={{
                              padding: "6px 8px",
                              marginBottom: 6,
                              borderRadius: 6,
                              background: "#e0f2fe",
                              border: "1px solid #38bdf8",
                              cursor: "grab",
                              fontSize: 13,
                            }}
                          >
                            <strong>{cid}</strong> · {rid}
                            <div style={{ fontSize: 11, color: "#334155" }}>
                              {c?.lecturer} ({c?.groups.join(", ")})
                            </div>
                          </div>
                        );
                      })}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};