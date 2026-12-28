import React, { useState } from "react";
import { checkMoveConflict, CourseIn, RoomIn, ScheduleMap } from "../api/client";

export type PortalRole = "admin" | "lecturer" | "student";

export interface SlotTimeMeta {
  label: string;
  range: string;
  periods: string;
  session: string;
  isLate: boolean;
}

export function getSlotTimeMeta(periodIdx: number, slotsPerDay: number): SlotTimeMeta {
  const table7: SlotTimeMeta[] = [
    { label: "Ca 1", range: "07:00 – 08:50", periods: "Tiết 1–2", session: "Sáng", isLate: false },
    { label: "Ca 2", range: "09:00 – 10:50", periods: "Tiết 3–4", session: "Sáng", isLate: false },
    { label: "Ca 3", range: "11:00 – 12:50", periods: "Tiết 5–6", session: "Trưa", isLate: false },
    { label: "Ca 4", range: "13:00 – 14:50", periods: "Tiết 7–8", session: "Chiều", isLate: false },
    { label: "Ca 5", range: "15:00 – 16:50", periods: "Tiết 9–10", session: "Chiều", isLate: false },
    { label: "Ca 6", range: "17:00 – 18:50", periods: "Tiết 11–12", session: "Chiều muộn", isLate: true },
    { label: "Ca 7", range: "19:00 – 20:50", periods: "Tiết 13–14", session: "Tối", isLate: true },
  ];
  if (slotsPerDay === 6) {
    return table7[periodIdx] ?? { label: `Ca ${periodIdx + 1}`, range: "", periods: "", session: "", isLate: periodIdx === 5 };
  }
  return table7[periodIdx] ?? { label: `Ca ${periodIdx + 1}`, range: "", periods: "", session: "", isLate: false };
}

interface Props {
  schedule: ScheduleMap;
  courses: CourseIn[];
  rooms: RoomIn[];
  days: number;
  slotsPerDay: number;
  onUpdate: (next: ScheduleMap) => void;
  role: PortalRole;
  selectedLecturer: string;
  selectedGroup: string;
  compareAll?: boolean;
}

const DAY_LABELS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"];

export const ScheduleGrid: React.FC<Props> = ({
  schedule,
  courses,
  rooms,
  days,
  slotsPerDay,
  onUpdate,
  role,
  selectedLecturer,
  selectedGroup,
  compareAll = false,
}) => {
  const [status, setStatus] = useState<{ ok: boolean; msg: string } | null>(null);
  const [draggedCourse, setDraggedCourse] = useState<string | null>(null);
  const [filterType, setFilterType] = useState<"all" | "lecturer" | "room" | "group">("all");
  const [filterValue, setFilterValue] = useState<string>("");

  const courseMap = new Map(courses.map((c) => [c.id, c]));
  const roomMap = new Map(rooms.map((r) => [r.id, r]));
  const lecturers = Array.from(new Set(courses.map((c) => c.lecturer))).sort();
  const groups = Array.from(new Set(courses.flatMap((c) => c.groups))).sort();

  const canDragCourse = (courseId: string): boolean => {
    if (role === "admin") return true;
    if (role === "lecturer") {
      const c = courseMap.get(courseId);
      return Boolean(selectedLecturer && c && c.lecturer === selectedLecturer);
    }
    return false;
  };

  const isHighlightedCourse = (courseId: string): boolean => {
    const c = courseMap.get(courseId);
    if (!c) return false;
    if (role === "lecturer" && selectedLecturer) return c.lecturer === selectedLecturer;
    if (role === "student" && selectedGroup) return c.groups.includes(selectedGroup);
    return true;
  };

  const handleDropOnSlot = async (targetSlot: number) => {
    if (!draggedCourse || !canDragCourse(draggedCourse)) {
      setDraggedCourse(null);
      return;
    }
    const current = schedule[draggedCourse];
    if (!current) return;

    const currentRoom = current[1];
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

    const d = Math.floor(targetSlot / slotsPerDay);
    const p = targetSlot % slotsPerDay;
    const meta = getSlotTimeMeta(p, slotsPerDay);

    if (!res.valid) {
      setStatus({ ok: false, msg: `Xung đột (${dt} ms): ${res.errors.join(" | ")}` });
    } else {
      const actionVerb = role === "lecturer" ? "Đề xuất đổi" : "Đã chuyển";
      setStatus({
        ok: true,
        msg: `${actionVerb} ${draggedCourse} sang ${DAY_LABELS[d] ?? `Ngày ${d + 1}`} · ${meta.label} (${meta.range}) – Phòng ${candidateRoom} (${dt} ms)`,
      });
      onUpdate({ ...schedule, [draggedCourse]: [targetSlot, candidateRoom] });
    }
    setDraggedCourse(null);
  };

  const matchesFilter = (courseId: string, roomId: string): boolean => {
    const c = courseMap.get(courseId);
    if (!c) return false;

    if (role === "lecturer" && selectedLecturer && !compareAll) {
      if (c.lecturer !== selectedLecturer) return false;
    }
    if (role === "student" && selectedGroup) {
      if (filterType === "room" && filterValue) {
        return roomId === filterValue;
      }
      if (filterType === "lecturer" && filterValue) {
        return c.lecturer === filterValue;
      }
      if (!compareAll && !c.groups.includes(selectedGroup)) return false;
    }

    if (filterType === "all" || !filterValue) return true;
    if (filterType === "lecturer") return c.lecturer === filterValue;
    if (filterType === "room") return roomId === filterValue;
    if (filterType === "group") return c.groups.includes(filterValue);
    return true;
  };

  return (
    <div>
      {/* Thanh lọc phụ & thông tin múi giờ */}
      <div
        style={{
          display: "flex",
          gap: 12,
          marginBottom: 10,
          alignItems: "center",
          flexWrap: "wrap",
          justifyContent: "space-between",
        }}
      >
        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <label style={{ fontWeight: 600, fontSize: 13 }}>
            {role === "admin" ? "Lọc hiển thị:" : "Tra cứu bổ sung:"}
          </label>
          <select
            value={filterType}
            onChange={(e) => {
              setFilterType(e.target.value as "all" | "lecturer" | "room" | "group");
              setFilterValue("");
            }}
            style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #cbd5e1", fontSize: 13 }}
          >
            <option value="all">
              {role === "lecturer"
                ? compareAll
                  ? "Toàn trường (đối chiếu)"
                  : `Lịch GV: ${selectedLecturer || "Tất cả"}`
                : role === "student"
                ? `Lịch lớp: ${selectedGroup || "Tất cả"}`
                : "Toàn trường"}
            </option>
            <option value="lecturer">Giảng viên</option>
            <option value="room">Phòng học</option>
            <option value="group">Lớp sinh viên</option>
          </select>

          {filterType !== "all" && (
            <select
              value={filterValue}
              onChange={(e) => setFilterValue(e.target.value)}
              style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #cbd5e1", fontSize: 13 }}
            >
              <option value="">-- Tất cả --</option>
              {filterType === "lecturer" && lecturers.map((l) => <option key={l} value={l}>{l}</option>)}
              {filterType === "room" && rooms.map((r) => <option key={r.id} value={r.id}>{r.id}</option>)}
              {filterType === "group" && groups.map((g) => <option key={g} value={g}>{g}</option>)}
            </select>
          )}
        </div>

        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            padding: "5px 12px",
            background: "#eff6ff",
            border: "1px solid #bfdbfe",
            borderRadius: 999,
            fontSize: 12.5,
            fontWeight: 600,
            color: "#1e3a8a",
          }}
        >
          <span>🕒 Múi giờ: GMT+7 (Asia/Ho_Chi_Minh)</span>
          <span style={{ color: "#93c5fd" }}>|</span>
          <span>
            {role === "student"
              ? "🔒 Chế độ chỉ đọc"
              : role === "lecturer"
              ? "✋ Chỉ kéo lớp phụ trách"
              : "✋ Kéo–thả toàn quyền"}
          </span>
        </div>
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
            fontSize: 13.5,
          }}
        >
          {status.msg}
        </div>
      )}

      {/* Bảng thời khóa biểu theo chuẩn đại học (Ca + khung giờ GMT+7 + Tiết) */}
      <div style={{ overflowX: "auto", borderRadius: 10, border: "1px solid #cbd5e1", boxShadow: "0 1px 3px rgba(15,23,42,0.06)" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", background: "#fff", tableLayout: "fixed" }}>
          <thead>
            <tr style={{ background: "#1b365d", color: "#fff" }}>
              <th style={{ border: "1px solid #334155", padding: "10px 6px", width: 132, fontSize: 13, textAlign: "center" }}>
                <div>Ca học / Thứ</div>
                <div style={{ fontSize: 10.5, fontWeight: 400, color: "#bfdbfe", marginTop: 2 }}>(GMT+7)</div>
              </th>
              {Array.from({ length: days }).map((_, d) => (
                <th key={d} style={{ border: "1px solid #334155", padding: "10px 6px", fontSize: 13.5, textAlign: "center" }}>
                  {DAY_LABELS[d] ?? `Ngày ${d + 1}`}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Array.from({ length: slotsPerDay }).map((_, p) => {
              const meta = getSlotTimeMeta(p, slotsPerDay);
              return (
                <tr key={p}>
                  <td
                    style={{
                      border: "1px solid #cbd5e1",
                      padding: "8px 6px",
                      textAlign: "center",
                      verticalAlign: "middle",
                      background: meta.isLate ? "#fffbeb" : "#f1f5f9",
                    }}
                  >
                    <div style={{ fontWeight: 700, fontSize: 13.5, color: meta.isLate ? "#92400e" : "#1b365d" }}>
                      {meta.label}
                    </div>
                    <div
                      style={{
                        display: "inline-block",
                        marginTop: 3,
                        padding: "2px 6px",
                        borderRadius: 4,
                        background: meta.isLate ? "#fef3c7" : "#dbeafe",
                        color: meta.isLate ? "#92400e" : "#1e40af",
                        fontSize: 11,
                        fontWeight: 600,
                        whiteSpace: "nowrap",
                      }}
                    >
                      {meta.range}
                    </div>
                    <div style={{ fontSize: 10.5, color: "#64748b", marginTop: 3 }}>
                      {meta.periods} · {meta.session}
                    </div>
                  </td>
                  {Array.from({ length: days }).map((_, d) => {
                    const slotIdx = d * slotsPerDay + p;
                    const items = Object.entries(schedule).filter(
                      ([cid, [s, r]]) => s === slotIdx && matchesFilter(cid, r)
                    );
                    const cellBg = draggedCourse
                      ? "#f0f9ff"
                      : meta.isLate
                      ? "#fffdf5"
                      : p % 2 === 1
                      ? "#f8fafc"
                      : "#fff";
                    return (
                      <td
                        key={slotIdx}
                        onDragOver={(e) => {
                          if (role !== "student") e.preventDefault();
                        }}
                        onDrop={() => handleDropOnSlot(slotIdx)}
                        style={{
                          border: "1px solid #cbd5e1",
                          padding: 6,
                          verticalAlign: "top",
                          minHeight: 74,
                          height: 82,
                          background: cellBg,
                        }}
                      >
                        {items.map(([cid, [, rid]]) => {
                          const c = courseMap.get(cid);
                          const cap = roomMap.get(rid)?.capacity;
                          const draggable = canDragCourse(cid);
                          const highlighted = isHighlightedCourse(cid);
                          const isOnline = rid.toLowerCase().includes("online");

                          const cardBg = !highlighted
                            ? "#f1f5f9"
                            : meta.isLate
                            ? "#fef3c7"
                            : isOnline
                            ? "#ecfdf5"
                            : "#e0f2fe";
                          const cardBorder = !highlighted
                            ? "#cbd5e1"
                            : meta.isLate
                            ? "#f59e0b"
                            : isOnline
                            ? "#10b981"
                            : "#38bdf8";

                          return (
                            <div
                              key={cid}
                              draggable={draggable}
                              onDragStart={() => {
                                if (draggable) setDraggedCourse(cid);
                              }}
                              onDragEnd={() => setDraggedCourse(null)}
                              title={
                                draggable
                                  ? "Kéo–thả để đổi ca (kiểm tra xung đột tức thời)"
                                  : "Chỉ xem (không có quyền chỉnh sửa lớp này)"
                              }
                              style={{
                                padding: "6px 7px",
                                marginBottom: 5,
                                borderRadius: 6,
                                background: cardBg,
                                border: `1px solid ${cardBorder}`,
                                borderLeft: `3px solid ${cardBorder}`,
                                cursor: draggable ? "grab" : "default",
                                opacity: highlighted ? 1 : 0.6,
                                fontSize: 12,
                                lineHeight: 1.3,
                              }}
                            >
                              <div style={{ display: "flex", justifyContent: "space-between", gap: 4, alignItems: "baseline" }}>
                                <strong style={{ color: "#0f172a" }}>{cid}</strong>
                                <span style={{ fontSize: 11, fontWeight: 700, color: isOnline ? "#065f46" : "#1e40af" }}>
                                  {rid}
                                </span>
                              </div>
                              <div style={{ fontSize: 11, color: "#334155", marginTop: 1 }}>
                                {c?.lecturer}
                              </div>
                              <div style={{ fontSize: 10.5, color: "#475569", display: "flex", justifyContent: "space-between", gap: 4, marginTop: 1 }}>
                                <span>{c?.groups.join(", ")}</span>
                                {c && (
                                  <span style={{ whiteSpace: "nowrap", fontWeight: 600 }}>
                                    {cap ? `${c.size}/${cap}` : c.size} SV
                                  </span>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
