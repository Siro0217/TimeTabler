import React, { useRef, useState } from "react";
import { ScheduleGrid } from "./components/ScheduleGrid";
import {
  CourseIn,
  RoomIn,
  ScheduleMap,
  ExtensionMetrics,
  solveSchedule,
  solveRobustSchedule,
  rescheduleLecturer,
  exportIcalFile,
  importExcelFile,
  downloadExcelTemplate,
  exportExcelSchedule,
  exportPdfSchedule,
} from "./api/client";

const INITIAL_COURSES: CourseIn[] = [];
const INITIAL_ROOMS: RoomIn[] = [];

const SAMPLE_COURSES: CourseIn[] = [
  { id: "CS101", lecturer: "GV_An", size: 45, groups: ["K68-CNTT"] },
  { id: "CS102", lecturer: "GV_An", size: 40, groups: ["K68-KHMT"] },
  { id: "CS103", lecturer: "GV_An", size: 35, groups: ["K69-CNTT"] },
  { id: "CS104", lecturer: "GV_An", size: 50, groups: ["K69-KHMT"] },
  { id: "MA101", lecturer: "GV_Binh", size: 60, groups: ["K68-CNTT", "K68-KHMT"] },
  { id: "MA102", lecturer: "GV_Binh", size: 55, groups: ["K69-CNTT"] },
  { id: "MA103", lecturer: "GV_Binh", size: 30, groups: ["K69-AI"] },
  { id: "PH101", lecturer: "GV_Chi", size: 42, groups: ["K68-CNTT"] },
  { id: "PH102", lecturer: "GV_Chi", size: 38, groups: ["K69-CNTT", "K69-AI"] },
  { id: "EN101", lecturer: "GV_Dung", size: 30, groups: ["K68-KHMT"] },
  { id: "EN102", lecturer: "GV_Dung", size: 28, groups: ["K69-KHMT"] },
  { id: "AI201", lecturer: "GV_Giang", size: 48, groups: ["K68-AI", "K68-KHMT"] },
  { id: "AI202", lecturer: "GV_Giang", size: 36, groups: ["K69-AI"] },
  { id: "AI203", lecturer: "GV_Giang", size: 44, groups: ["K68-CNTT"] },
  { id: "SE201", lecturer: "GV_Hoa", size: 52, groups: ["K68-CNTT"] },
  { id: "SE202", lecturer: "GV_Hoa", size: 34, groups: ["K69-CNTT"] },
  { id: "DB201", lecturer: "GV_Khanh", size: 46, groups: ["K68-KHMT"] },
  { id: "DB202", lecturer: "GV_Khanh", size: 40, groups: ["K69-AI"] },
];

const SAMPLE_ROOMS: RoomIn[] = [
  { id: "P301", capacity: 70 },
  { id: "P302", capacity: 60 },
  { id: "P303", capacity: 50 },
  { id: "P304", capacity: 45 },
  { id: "P305", capacity: 35 },
];

const DAY_LABELS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"];

export default function App() {
  const [courses, setCourses] = useState<CourseIn[]>(INITIAL_COURSES);
  const [rooms, setRooms] = useState<RoomIn[]>(INITIAL_ROOMS);
  const [schedule, setSchedule] = useState<ScheduleMap>({});
  const [penalty, setPenalty] = useState<number | null>(null);
  const [extMetrics, setExtMetrics] = useState<ExtensionMetrics | null>(null);
  const [cgLpBound, setCgLpBound] = useState<number | null>(null);
  const [numColumns, setNumColumns] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string>("");
  const [showDataPanel, setShowDataPanel] = useState(false);

  // Form thêm nhanh F1
  const [newCourse, setNewCourse] = useState({ id: "", lecturer: "", size: 40, groups: "" });
  const [newRoom, setNewRoom] = useState({ id: "", capacity: 50 });
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Trạng thái F4: Báo bận theo Thứ + Ca
  const [busyLecturer, setBusyLecturer] = useState("");
  const [busyDay, setBusyDay] = useState(0);
  const [busyPeriod, setBusyPeriod] = useState(0);

  const days = 6;
  const slotsPerDay = 6;

  const lecturers = Array.from(new Set(courses.map((c) => c.lecturer)));

  const handleImportExcel = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const data = await importExcelFile(file);
      if (data.courses.length > 0) setCourses(data.courses);
      if (data.rooms.length > 0) setRooms(data.rooms);
      setSchedule({});
      setPenalty(null);
      if (data.courses.length > 0) setBusyLecturer(data.courses[0].lecturer);
      setMessage(`Đã nhập F1 từ Excel: ${data.courses.length} lớp học phần, ${data.rooms.length} phòng học.`);
    } catch (err) {
      setMessage(`Lỗi nhập Excel (F1): ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      e.target.value = "";
    }
  };

  const handleAddCourse = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCourse.id.trim() || !newCourse.lecturer.trim()) return;
    const groups = newCourse.groups
      .split(",")
      .map((g) => g.trim())
      .filter(Boolean);
    setCourses((prev) => [
      ...prev.filter((c) => c.id !== newCourse.id.trim()),
      {
        id: newCourse.id.trim(),
        lecturer: newCourse.lecturer.trim(),
        size: Number(newCourse.size) || 30,
        groups: groups.length > 0 ? groups : ["Chung"],
      },
    ]);
    setNewCourse({ id: "", lecturer: "", size: 40, groups: "" });
  };

  const handleAddRoom = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRoom.id.trim()) return;
    setRooms((prev) => [
      ...prev.filter((r) => r.id !== newRoom.id.trim()),
      { id: newRoom.id.trim(), capacity: Number(newRoom.capacity) || 40 },
    ]);
    setNewRoom({ id: "", capacity: 50 });
  };

  const handleLoadSample = () => {
    setCourses(SAMPLE_COURSES);
    setRooms(SAMPLE_ROOMS);
    setSchedule({});
    setPenalty(null);
    setExtMetrics(null);
    setCgLpBound(null);
    setNumColumns(null);
    setBusyLecturer(SAMPLE_COURSES[0].lecturer);
    setMessage(`Đã nạp dữ liệu mẫu: ${SAMPLE_COURSES.length} lớp học phần, ${SAMPLE_ROOMS.length} phòng học.`);
  };

  const handleSolve = async () => {
    setLoading(true);
    setMessage("");
    try {
      const res = await solveSchedule({
        courses,
        rooms,
        num_slots: days * slotsPerDay,
        slots_per_day: slotsPerDay,
        sa_iterations: 1500,
      });
      setSchedule(res.schedule);
      setPenalty(res.soft_penalty);
      setExtMetrics(res.metrics ?? null);
      setCgLpBound(null);
      setNumColumns(null);
      setMessage(`Xếp lịch thành công (${Object.keys(res.schedule).length} lớp). Điểm phạt mềm: ${res.soft_penalty}`);
    } catch (err) {
      setMessage(`Lỗi: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setLoading(false);
    }
  };

  const handleSolveRobust = async () => {
    setLoading(true);
    setMessage("");
    try {
      const res = await solveRobustSchedule({
        courses,
        rooms,
        num_slots: days * slotsPerDay,
        slots_per_day: slotsPerDay,
        sa_iterations: 1500,
      });
      setSchedule(res.schedule);
      setPenalty(res.soft_penalty);
      setExtMetrics(res.metrics ?? null);
      setCgLpBound(res.cg_lp_bound ?? null);
      setNumColumns(res.num_columns ?? null);
      setMessage(
        `Xếp lịch Bền vững & Sinh cột thành công (${Object.keys(res.schedule).length} lớp). ` +
          `Phạt mềm: ${res.soft_penalty}, Max phạt/GV: ${res.metrics?.max_lecturer_penalty ?? "-"}, ` +
          `E[Δ]: ${res.metrics?.expected_disruption ?? "-"}, Cận LP Sinh cột: ${res.cg_lp_bound ?? "-"}`
      );
    } catch (err) {
      setMessage(`Lỗi mở rộng: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setLoading(false);
    }
  };

  const handleReschedule = async () => {
    try {
      const busySlot = busyDay * slotsPerDay + busyPeriod;
      const t0 = performance.now();
      const res = await rescheduleLecturer(
        schedule,
        busyLecturer,
        busySlot,
        courses,
        rooms,
        days * slotsPerDay,
        slotsPerDay
      );
      const dt = (performance.now() - t0).toFixed(1);
      setSchedule(res.schedule);
      setMessage(
        `Xếp lại cục bộ thành công (${dt} ms). Lớp bị thay đổi: ${
          res.changed_courses.length > 0 ? res.changed_courses.join(", ") : "Không có"
        }`
      );
    } catch (err) {
      setMessage(`Lỗi F4: ${err instanceof Error ? err.message : String(err)}`);
    }
  };
  const handleClearSchedule = () => {
    setSchedule({});
    setPenalty(null);
    setExtMetrics(null);
    setCgLpBound(null);
    setNumColumns(null);
    setMessage("Đã xóa toàn bộ thời khóa biểu.");
  };
  return (
    <main
      style={{
        fontFamily: "system-ui, sans-serif",
        padding: 24,
        color: "#1e293b",
        background: "#f8fafc",
        minHeight: "100vh",
      }}
    >
      <h1 style={{ marginTop: 0 }}>TimeTabler – Hệ thống xếp thời khóa biểu học kỳ</h1>

      {/* Thanh công cụ F1 - F5 */}
      <div style={{ display: "flex", gap: 10, marginBottom: 16, flexWrap: "wrap", alignItems: "center" }}>
        <input
          ref={fileInputRef}
          type="file"
          accept=".xlsx,.xls"
          style={{ display: "none" }}
          onChange={handleImportExcel}
        />
        <button
          onClick={() => fileInputRef.current?.click()}
          style={{
            padding: "8px 14px",
            background: "#2563eb",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          Nhập Excel (F1)
        </button>

        <button
          onClick={downloadExcelTemplate}
          style={{
            padding: "8px 12px",
            background: "#fff",
            color: "#334155",
            border: "1px solid #cbd5e1",
            borderRadius: 6,
            cursor: "pointer",
          }}
        >
          Tải mẫu .xlsx
        </button>

        <button
          onClick={() => setShowDataPanel((v) => !v)}
          style={{
            padding: "8px 12px",
            background: showDataPanel ? "#e2e8f0" : "#fff",
            color: "#334155",
            border: "1px solid #cbd5e1",
            borderRadius: 6,
            cursor: "pointer",
          }}
        >
          {showDataPanel ? "Ẩn dữ liệu F1" : `Quản lý dữ liệu (${courses.length} lớp, ${rooms.length} phòng)`}
        </button>

        <button
          onClick={handleLoadSample}
          style={{
            padding: "8px 14px",
            background: "#4f46e5",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          Nạp dữ liệu mẫu (18 lớp)
        </button>

        <button
          onClick={handleSolve}
          disabled={loading}
          style={{
            padding: "8px 16px",
            background: "#0284c7",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          {loading ? "Đang xếp lịch..." : "Xếp lịch tự động (F2)"}
        </button>

        <button
          onClick={handleSolveRobust}
          disabled={loading || courses.length === 0}
          style={{
            padding: "8px 14px",
            background: "#7c3aed",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          Xếp lịch Bền vững &amp; Sinh cột (Mở rộng)
        </button>

        <button
          onClick={() => exportIcalFile(schedule)}
          disabled={Object.keys(schedule).length === 0}
          style={{
            padding: "8px 14px",
            background: "#475569",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: "pointer",
          }}
        >
          Xuất lịch .ics (F5)
        </button>
        <button
          onClick={() => exportExcelSchedule(schedule, courses, slotsPerDay)}
          disabled={Object.keys(schedule).length === 0}
          style={{
            padding: "8px 14px",
            background: "#15803d",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          Xuất Excel (.xlsx)
        </button>

        <button
          onClick={() => exportPdfSchedule(schedule, courses, days, slotsPerDay, penalty)}
          disabled={Object.keys(schedule).length === 0}
          style={{
            padding: "8px 14px",
            background: "#b91c1c",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          Xuất PDF
        </button>
        <button
          onClick={handleClearSchedule}
          disabled={Object.keys(schedule).length === 0}
          style={{
            padding: "8px 14px",
            background: "#dc2626",
            color: "#fff",
            border: "none",
            borderRadius: 6,
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          Xóa TKB
        </button>

        {/* Xếp lại cục bộ F4 */}
        <div style={{ display: "flex", gap: 6, alignItems: "center", marginLeft: "auto" }}>
          <span style={{ fontSize: 13, fontWeight: 600 }}>Báo bận (F4):</span>
          <select
            value={busyLecturer}
            onChange={(e) => setBusyLecturer(e.target.value)}
            style={{ padding: "6px 8px", borderRadius: 6, border: "1px solid #cbd5e1" }}
          >
            {lecturers.map((l) => (
              <option key={l} value={l}>{l}</option>
            ))}
          </select>
          <select
            value={busyDay}
            onChange={(e) => setBusyDay(Number(e.target.value))}
            style={{ padding: "6px 8px", borderRadius: 6, border: "1px solid #cbd5e1" }}
          >
            {DAY_LABELS.map((label, idx) => (
              <option key={label} value={idx}>{label}</option>
            ))}
          </select>
          <select
            value={busyPeriod}
            onChange={(e) => setBusyPeriod(Number(e.target.value))}
            style={{ padding: "6px 8px", borderRadius: 6, border: "1px solid #cbd5e1" }}
          >
            {Array.from({ length: slotsPerDay }).map((_, p) => (
              <option key={p} value={p}>Ca {p + 1}</option>
            ))}
          </select>
          <button
            onClick={handleReschedule}
            disabled={Object.keys(schedule).length === 0}
            style={{
              padding: "6px 12px",
              background: "#0f766e",
              color: "#fff",
              border: "none",
              borderRadius: 6,
              cursor: "pointer",
            }}
          >
            Xếp lại cục bộ
          </button>
        </div>
      </div>

      {/* Panel quản lý dữ liệu F1 */}
      {showDataPanel && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "2fr 1fr",
            gap: 16,
            padding: 16,
            marginBottom: 16,
            background: "#fff",
            border: "1px solid #cbd5e1",
            borderRadius: 8,
          }}
        >
          <div>
            <h3 style={{ marginTop: 0 }}>Danh sách lớp học phần ({courses.length})</h3>
            <form onSubmit={handleAddCourse} style={{ display: "flex", gap: 6, marginBottom: 10, flexWrap: "wrap" }}>
              <input
                placeholder="Mã lớp (VD: IT201)"
                value={newCourse.id}
                onChange={(e) => setNewCourse({ ...newCourse, id: e.target.value })}
                style={{ padding: 6, width: 110, border: "1px solid #cbd5e1", borderRadius: 4 }}
              />
              <input
                placeholder="Giảng viên"
                value={newCourse.lecturer}
                onChange={(e) => setNewCourse({ ...newCourse, lecturer: e.target.value })}
                style={{ padding: 6, width: 110, border: "1px solid #cbd5e1", borderRadius: 4 }}
              />
              <input
                type="number"
                placeholder="Sĩ số"
                value={newCourse.size}
                onChange={(e) => setNewCourse({ ...newCourse, size: Number(e.target.value) })}
                style={{ padding: 6, width: 70, border: "1px solid #cbd5e1", borderRadius: 4 }}
              />
              <input
                placeholder="Lớp SV (cách dấu phẩy)"
                value={newCourse.groups}
                onChange={(e) => setNewCourse({ ...newCourse, groups: e.target.value })}
                style={{ padding: 6, flex: 1, minWidth: 130, border: "1px solid #cbd5e1", borderRadius: 4 }}
              />
              <button type="submit" style={{ padding: "6px 12px", background: "#0284c7", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer" }}>
                Thêm
              </button>
            </form>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {courses.map((c) => (
                <span
                  key={c.id}
                  style={{
                    padding: "4px 8px",
                    background: "#f1f5f9",
                    borderRadius: 4,
                    fontSize: 13,
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 6,
                  }}
                >
                  <strong>{c.id}</strong> ({c.lecturer}, {c.size} SV)
                  <button
                    onClick={() => setCourses((prev) => prev.filter((x) => x.id !== c.id))}
                    style={{ border: "none", background: "transparent", color: "#dc2626", cursor: "pointer", fontWeight: 700 }}
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          </div>

          <div>
            <h3 style={{ marginTop: 0 }}>Phòng học ({rooms.length})</h3>
            <form onSubmit={handleAddRoom} style={{ display: "flex", gap: 6, marginBottom: 10 }}>
              <input
                placeholder="Mã phòng"
                value={newRoom.id}
                onChange={(e) => setNewRoom({ ...newRoom, id: e.target.value })}
                style={{ padding: 6, width: 90, border: "1px solid #cbd5e1", borderRadius: 4 }}
              />
              <input
                type="number"
                placeholder="Sức chứa"
                value={newRoom.capacity}
                onChange={(e) => setNewRoom({ ...newRoom, capacity: Number(e.target.value) })}
                style={{ padding: 6, width: 80, border: "1px solid #cbd5e1", borderRadius: 4 }}
              />
              <button type="submit" style={{ padding: "6px 12px", background: "#0284c7", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer" }}>
                Thêm
              </button>
            </form>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {rooms.map((r) => (
                <span
                  key={r.id}
                  style={{
                    padding: "4px 8px",
                    background: "#f1f5f9",
                    borderRadius: 4,
                    fontSize: 13,
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 6,
                  }}
                >
                  <strong>{r.id}</strong> ({r.capacity} chỗ)
                  <button
                    onClick={() => setRooms((prev) => prev.filter((x) => x.id !== r.id))}
                    style={{ border: "none", background: "transparent", color: "#dc2626", cursor: "pointer", fontWeight: 700 }}
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      {extMetrics && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
            gap: 10,
            marginBottom: 16,
          }}
        >
          {[
            { label: "Phạt mềm tổng", value: String(extMetrics.total_soft_penalty), color: "#0284c7" },
            { label: "Max phạt / GV (Công bằng)", value: String(extMetrics.max_lecturer_penalty), color: "#7c3aed" },
            { label: "Chỉ số Jain fairness", value: String(extMetrics.jain_fairness), color: "#0f766e" },
            { label: "Kỳ vọng xáo trộn E[Δ]", value: String(extMetrics.expected_disruption), color: "#b45309" },
            { label: "Lớp mong manh (0 dự phòng)", value: String(extMetrics.fragile_courses), color: "#dc2626" },
            ...(cgLpBound !== null
              ? [{ label: `Cận LP Sinh cột (${numColumns ?? 0} cột)`, value: String(cgLpBound), color: "#1d4ed8" }]
              : []),
          ].map((card) => (
            <div
              key={card.label}
              style={{
                background: "#fff",
                border: "1px solid #cbd5e1",
                borderLeft: `4px solid ${card.color}`,
                borderRadius: 8,
                padding: "10px 12px",
              }}
            >
              <div style={{ fontSize: 12, color: "#475569" }}>{card.label}</div>
              <div style={{ fontSize: 20, fontWeight: 700, color: card.color, marginTop: 2 }}>{card.value}</div>
            </div>
          ))}
        </div>
      )}

      {message && (
        <div
          style={{
            padding: "10px 14px",
            marginBottom: 16,
            borderRadius: 8,
            background: "#e2e8f0",
            fontSize: 14,
          }}
        >
          {message} {penalty !== null && `| Phạt mềm hiện tại: ${penalty}`}
        </div>
      )}

      <ScheduleGrid
        schedule={schedule}
        courses={courses}
        rooms={rooms}
        days={days}
        slotsPerDay={slotsPerDay}
        onUpdate={setSchedule}
      />
    </main>
  );
}