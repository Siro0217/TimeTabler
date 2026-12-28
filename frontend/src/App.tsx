import React, { useMemo, useRef, useState } from "react";
import { getSlotTimeMeta, PortalRole, ScheduleGrid } from "./components/ScheduleGrid";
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
  const [courses, setCourses] = useState<CourseIn[]>([]);
  const [rooms, setRooms] = useState<RoomIn[]>([]);
  const [schedule, setSchedule] = useState<ScheduleMap>({});
  const [penalty, setPenalty] = useState<number | null>(null);
  const [extMetrics, setExtMetrics] = useState<ExtensionMetrics | null>(null);
  const [cgLpBound, setCgLpBound] = useState<number | null>(null);
  const [numColumns, setNumColumns] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string>("");
  const [showDataPanel, setShowDataPanel] = useState(false);

  // Vai trò cổng thông tin đại học (Phòng Đào tạo / Giảng viên / Sinh viên)
  const [role, setRole] = useState<PortalRole>("admin");
  const [selectedLecturer, setSelectedLecturer] = useState<string>("");
  const [selectedGroup, setSelectedGroup] = useState<string>("");
  const [compareAll, setCompareAll] = useState(false);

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

  const lecturers = useMemo(() => Array.from(new Set(courses.map((c) => c.lecturer))).sort(), [courses]);
  const studentGroups = useMemo(() => Array.from(new Set(courses.flatMap((c) => c.groups))).sort(), [courses]);

  // Lọc dữ liệu theo cổng đang chọn để xuất lịch cá nhân & bảng học phần
  const scopedEntries = useMemo(() => {
    const courseMap = new Map(courses.map((c) => [c.id, c]));
    return Object.entries(schedule)
      .filter(([cid]) => {
        const c = courseMap.get(cid);
        if (!c) return false;
        if (role === "lecturer" && selectedLecturer) return c.lecturer === selectedLecturer;
        if (role === "student" && selectedGroup) return c.groups.includes(selectedGroup);
        return true;
      })
      .sort((a, b) => a[1][0] - b[1][0]);
  }, [schedule, courses, role, selectedLecturer, selectedGroup]);

  const scopedSchedule: ScheduleMap = useMemo(
    () => Object.fromEntries(scopedEntries),
    [scopedEntries]
  );

  const scopedCourses: CourseIn[] = useMemo(() => {
    const ids = new Set(scopedEntries.map(([cid]) => cid));
    return courses.filter((c) => ids.has(c.id));
  }, [scopedEntries, courses]);

  // Thống kê cá nhân cho Cổng Giảng viên / Cổng Sinh viên
  const portalStats = useMemo(() => {
    const totalStudents = scopedCourses.reduce((acc, c) => acc + c.size, 0);
    const daySet = new Set(scopedEntries.map(([, [s]]) => Math.floor(s / slotsPerDay)));
    const lateCount = scopedEntries.filter(([, [s]]) => s % slotsPerDay === slotsPerDay - 1).length;
    const slotCount = new Map<number, number>();
    scopedEntries.forEach(([, [s]]) => slotCount.set(s, (slotCount.get(s) ?? 0) + 1));
    const conflictCount = Array.from(slotCount.values()).filter((n) => n > 1).length;
    return {
      count: scopedEntries.length,
      totalStudents,
      activeDays: daySet.size,
      lateCount,
      conflictCount,
    };
  }, [scopedCourses, scopedEntries, slotsPerDay]);

  const canManageData = role === "admin";
  const canSolveAll = role === "admin";
  const canReschedule = role === "admin" || role === "lecturer";
  const canClearAll = role === "admin";

  const effectiveBusyLecturer = role === "lecturer" && selectedLecturer ? selectedLecturer : busyLecturer;

  const ensureDefaults = (nextCourses: CourseIn[]) => {
    const lecs = Array.from(new Set(nextCourses.map((c) => c.lecturer))).sort();
    const grps = Array.from(new Set(nextCourses.flatMap((c) => c.groups))).sort();
    if (lecs.length > 0) {
      setSelectedLecturer((prev) => (prev && lecs.includes(prev) ? prev : lecs[0]));
      setBusyLecturer((prev) => (prev && lecs.includes(prev) ? prev : lecs[0]));
    }
    if (grps.length > 0) {
      setSelectedGroup((prev) => (prev && grps.includes(prev) ? prev : grps[0]));
    }
  };

  const handleImportExcel = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const data = await importExcelFile(file);
      if (data.courses.length > 0) setCourses(data.courses);
      if (data.rooms.length > 0) setRooms(data.rooms);
      setSchedule({});
      setPenalty(null);
      setExtMetrics(null);
      ensureDefaults(data.courses);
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
    const groups = newCourse.groups.split(",").map((g) => g.trim()).filter(Boolean);
    const updated = [
      ...courses.filter((c) => c.id !== newCourse.id.trim()),
      {
        id: newCourse.id.trim(),
        lecturer: newCourse.lecturer.trim(),
        size: Number(newCourse.size) || 30,
        groups: groups.length > 0 ? groups : ["Chung"],
      },
    ];
    setCourses(updated);
    ensureDefaults(updated);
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
    ensureDefaults(SAMPLE_COURSES);
    setMessage(`Đã nạp dữ liệu mẫu: ${SAMPLE_COURSES.length} lớp học phần, ${SAMPLE_ROOMS.length} phòng học.`);
  };

  const handleLoadAndSolveSample = async () => {
    setLoading(true);
    setMessage("");
    try {
      setCourses(SAMPLE_COURSES);
      setRooms(SAMPLE_ROOMS);
      ensureDefaults(SAMPLE_COURSES);
      const res = await solveSchedule({
        courses: SAMPLE_COURSES,
        rooms: SAMPLE_ROOMS,
        num_slots: days * slotsPerDay,
        slots_per_day: slotsPerDay,
        sa_iterations: 1500,
      });
      setSchedule(res.schedule);
      setPenalty(res.soft_penalty);
      setExtMetrics(res.metrics ?? null);
      setCgLpBound(null);
      setNumColumns(null);
      setMessage(`Đã nạp và xếp lịch mẫu thành công (${Object.keys(res.schedule).length} lớp). Điểm phạt mềm: ${res.soft_penalty}`);
    } catch (err) {
      setMessage(`Lỗi: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setLoading(false);
    }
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
        effectiveBusyLecturer,
        busySlot,
        courses,
        rooms,
        days * slotsPerDay,
        slotsPerDay
      );
      const dt = (performance.now() - t0).toFixed(1);
      setSchedule(res.schedule);
      const meta = getSlotTimeMeta(busyPeriod, slotsPerDay);
      setMessage(
        `Xếp lại cục bộ cho ${effectiveBusyLecturer} (${DAY_LABELS[busyDay]} · ${meta.label} ${meta.range}) thành công (${dt} ms). Lớp thay đổi: ${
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

  const roleBtnStyle = (active: boolean, color: string): React.CSSProperties => ({
    padding: "8px 14px",
    borderRadius: 8,
    border: active ? `2px solid ${color}` : "1px solid #cbd5e1",
    background: active ? color : "#fff",
    color: active ? "#fff" : "#1e293b",
    fontWeight: 700,
    fontSize: 13.5,
    cursor: "pointer",
  });

  const lockedBtnStyle = (disabled: boolean, activeBg: string): React.CSSProperties => ({
    padding: "8px 13px",
    background: disabled ? "#e2e8f0" : activeBg,
    color: disabled ? "#94a3b8" : "#fff",
    border: "none",
    borderRadius: 6,
    cursor: disabled ? "not-allowed" : "pointer",
    fontWeight: 600,
    fontSize: 13,
  });

  return (
    <main
      style={{
        fontFamily: "system-ui, -apple-system, Segoe UI, sans-serif",
        padding: 20,
        color: "#1e293b",
        background: "#f8fafc",
        minHeight: "100vh",
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: 8, marginBottom: 12 }}>
        <h1 style={{ margin: 0, fontSize: 26, color: "#0f172a" }}>
          TimeTabler – Hệ thống xếp thời khóa biểu học kỳ
        </h1>
        <span style={{ fontSize: 12.5, color: "#475569", fontWeight: 600 }}>
          Chuẩn giờ học đại học · Múi giờ GMT+7 (Việt Nam)
        </span>
      </div>

      {/* Thanh chọn vai trò Cổng thông tin: Phòng Đào tạo / Giảng viên / Sinh viên */}
      <section
        style={{
          background: "#fff",
          border: "1px solid #cbd5e1",
          borderRadius: 10,
          padding: "12px 14px",
          marginBottom: 12,
          boxShadow: "0 1px 2px rgba(15,23,42,0.05)",
        }}
      >
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
          <button onClick={() => { setRole("admin"); setCompareAll(false); }} style={roleBtnStyle(role === "admin", "#1b365d")}>
            🏛️ Phòng Đào tạo
          </button>

          {/* Select 1: Giảng viên */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              padding: "4px 8px",
              borderRadius: 8,
              border: role === "lecturer" ? "2px solid #0f766e" : "1px solid #cbd5e1",
              background: role === "lecturer" ? "#f0fdfa" : "#f8fafc",
            }}
          >
            <button
              onClick={() => {
                setRole("lecturer");
                if (!selectedLecturer && lecturers.length > 0) setSelectedLecturer(lecturers[0]);
              }}
              style={{
                border: "none",
                background: "transparent",
                fontWeight: 700,
                fontSize: 13.5,
                color: role === "lecturer" ? "#0f766e" : "#334155",
                cursor: "pointer",
                padding: "4px 4px",
              }}
            >
              👨‍🏫 Giảng viên:
            </button>
            <select
              aria-label="Chọn Giảng viên"
              value={selectedLecturer}
              onChange={(e) => {
                const v = e.target.value;
                setSelectedLecturer(v);
                setBusyLecturer(v);
                setRole("lecturer");
              }}
              style={{ padding: "5px 8px", borderRadius: 6, border: "1px solid #94a3b8", fontSize: 13, minWidth: 140 }}
            >
              {lecturers.length === 0 ? (
                <option value="">-- Chưa có dữ liệu --</option>
              ) : (
                lecturers.map((l) => <option key={l} value={l}>{l}</option>)
              )}
            </select>
          </div>

          {/* Select 2: Sinh viên */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              padding: "4px 8px",
              borderRadius: 8,
              border: role === "student" ? "2px solid #2563eb" : "1px solid #cbd5e1",
              background: role === "student" ? "#eff6ff" : "#f8fafc",
            }}
          >
            <button
              onClick={() => {
                setRole("student");
                setCompareAll(false);
                if (!selectedGroup && studentGroups.length > 0) setSelectedGroup(studentGroups[0]);
              }}
              style={{
                border: "none",
                background: "transparent",
                fontWeight: 700,
                fontSize: 13.5,
                color: role === "student" ? "#1d4ed8" : "#334155",
                cursor: "pointer",
                padding: "4px 4px",
              }}
            >
              🎓 Sinh viên:
            </button>
            <select
              aria-label="Chọn Lớp Sinh viên"
              value={selectedGroup}
              onChange={(e) => {
                setSelectedGroup(e.target.value);
                setRole("student");
                setCompareAll(false);
              }}
              style={{ padding: "5px 8px", borderRadius: 6, border: "1px solid #94a3b8", fontSize: 13, minWidth: 140 }}
            >
              {studentGroups.length === 0 ? (
                <option value="">-- Chưa có dữ liệu --</option>
              ) : (
                studentGroups.map((g) => <option key={g} value={g}>{g}</option>)
              )}
            </select>
          </div>

          {role === "lecturer" && Object.keys(schedule).length > 0 && (
            <label style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 12.5, color: "#0f766e", fontWeight: 600, marginLeft: 4 }}>
              <input type="checkbox" checked={compareAll} onChange={(e) => setCompareAll(e.target.checked)} />
              Đối chiếu toàn trường
            </label>
          )}

          {Object.keys(schedule).length === 0 && (
            <button
              onClick={handleLoadAndSolveSample}
              disabled={loading}
              style={{
                marginLeft: "auto",
                padding: "7px 13px",
                background: "#4f46e5",
                color: "#fff",
                border: "none",
                borderRadius: 6,
                cursor: "pointer",
                fontWeight: 600,
                fontSize: 13,
              }}
            >
              ⚡ Nạp & xếp lịch mẫu ngay
            </button>
          )}
        </div>

        {/* Dải hiển thị rõ quyền hạn theo chuẩn cổng ĐH */}
        <div
          style={{
            marginTop: 10,
            paddingTop: 8,
            borderTop: "1px dashed #e2e8f0",
            display: "flex",
            flexWrap: "wrap",
            gap: 14,
            fontSize: 12,
          }}
        >
          {role === "admin" && (
            <span style={{ color: "#1b365d", fontWeight: 600 }}>
              ✓ Toàn quyền quản trị: Nhập Excel (F1) · Xếp lịch tự động (F2) &amp; Mở rộng · Kéo–thả mọi lớp · Báo bận F4 · Xuất toàn trường (F5) · Xóa TKB
            </span>
          )}
          {role === "lecturer" && (
            <>
              <span style={{ color: "#0f766e", fontWeight: 600 }}>
                ✓ Được phép: Xem lịch dạy (GMT+7) · Báo bận &amp; xếp lại cục bộ (F4) cho <u>{selectedLecturer || "bản thân"}</u> · Kéo–thả đề xuất đổi lớp phụ trách · Xuất lịch dạy cá nhân (.ics/.xlsx/PDF)
              </span>
              <span style={{ color: "#b91c1c", fontWeight: 600 }}>
                🔒 Bị khóa: Nhập/sửa dữ liệu gốc (F1) · Xếp lại toàn trường (F2) · Báo bận thay GV khác · Xóa TKB
              </span>
            </>
          )}
          {role === "student" && (
            <>
              <span style={{ color: "#1d4ed8", fontWeight: 600 }}>
                ✓ Được phép: Xem TKB cá nhân lớp <u>{selectedGroup || "..."}</u> (GMT+7) · Tra cứu phòng/giảng viên · Xuất lịch học (.ics/.xlsx/PDF)
              </span>
              <span style={{ color: "#b91c1c", fontWeight: 600 }}>
                🔒 Bị khóa (Chỉ đọc): Kéo–thả sửa lịch · Báo bận (F4) · Nhập/sửa dữ liệu (F1) · Xếp lịch (F2) · Xóa TKB
              </span>
            </>
          )}
        </div>
      </section>

      {/* Thanh công cụ chức năng (tự khóa nút theo phân quyền) */}
      <div style={{ display: "flex", gap: 8, marginBottom: 14, flexWrap: "wrap", alignItems: "center" }}>
        <input ref={fileInputRef} type="file" accept=".xlsx,.xls" style={{ display: "none" }} onChange={handleImportExcel} />
        <button
          onClick={() => canManageData && fileInputRef.current?.click()}
          disabled={!canManageData}
          title={canManageData ? "Nhập file Excel" : "Chỉ Phòng Đào tạo được nhập dữ liệu gốc"}
          style={lockedBtnStyle(!canManageData, "#2563eb")}
        >
          {canManageData ? "Nhập Excel (F1)" : "🔒 Nhập Excel (F1)"}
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
            fontSize: 13,
          }}
        >
          Tải mẫu .xlsx
        </button>

        <button
          onClick={() => canManageData && setShowDataPanel((v) => !v)}
          disabled={!canManageData}
          style={{
            padding: "8px 12px",
            background: !canManageData ? "#e2e8f0" : showDataPanel ? "#e2e8f0" : "#fff",
            color: !canManageData ? "#94a3b8" : "#334155",
            border: "1px solid #cbd5e1",
            borderRadius: 6,
            cursor: !canManageData ? "not-allowed" : "pointer",
            fontSize: 13,
          }}
        >
          {!canManageData ? "🔒 Quản lý dữ liệu" : showDataPanel ? "Ẩn dữ liệu F1" : `Quản lý dữ liệu (${courses.length} lớp, ${rooms.length} phòng)`}
        </button>

        <button
          onClick={handleLoadSample}
          disabled={!canManageData}
          style={lockedBtnStyle(!canManageData, "#4f46e5")}
        >
          {canManageData ? "Nạp dữ liệu mẫu (18 lớp)" : "🔒 Nạp dữ liệu mẫu"}
        </button>

        <button
          onClick={handleSolve}
          disabled={!canSolveAll || loading}
          style={lockedBtnStyle(!canSolveAll || loading, "#0284c7")}
        >
          {!canSolveAll ? "🔒 Xếp lịch tự động (F2)" : loading ? "Đang xếp lịch..." : "Xếp lịch tự động (F2)"}
        </button>

        <button
          onClick={handleSolveRobust}
          disabled={!canSolveAll || loading || courses.length === 0}
          style={lockedBtnStyle(!canSolveAll || loading || courses.length === 0, "#7c3aed")}
        >
          {!canSolveAll ? "🔒 Bền vững & Sinh cột" : "Xếp lịch Bền vững & Sinh cột"}
        </button>

        <button
          onClick={() => exportIcalFile(role === "admin" ? schedule : scopedSchedule)}
          disabled={scopedEntries.length === 0}
          style={lockedBtnStyle(scopedEntries.length === 0, "#475569")}
        >
          {role === "admin" ? "Xuất .ics (F5)" : "Xuất .ics cá nhân"}
        </button>

        <button
          onClick={() =>
            exportExcelSchedule(
              role === "admin" ? schedule : scopedSchedule,
              role === "admin" ? courses : scopedCourses,
              slotsPerDay
            )
          }
          disabled={scopedEntries.length === 0}
          style={lockedBtnStyle(scopedEntries.length === 0, "#15803d")}
        >
          {role === "admin" ? "Xuất Excel (.xlsx)" : "Xuất Excel cá nhân"}
        </button>

        <button
          onClick={() =>
            exportPdfSchedule(
              role === "admin" ? schedule : scopedSchedule,
              role === "admin" ? courses : scopedCourses,
              days,
              slotsPerDay,
              role === "admin" ? penalty : null
            )
          }
          disabled={scopedEntries.length === 0}
          style={lockedBtnStyle(scopedEntries.length === 0, "#b91c1c")}
        >
          {role === "admin" ? "Xuất PDF" : "In PDF cá nhân"}
        </button>

        <button
          onClick={handleClearSchedule}
          disabled={!canClearAll || Object.keys(schedule).length === 0}
          style={lockedBtnStyle(!canClearAll || Object.keys(schedule).length === 0, "#dc2626")}
        >
          {canClearAll ? "Xóa TKB" : "🔒 Xóa TKB"}
        </button>

        {/* Xếp lại cục bộ F4 (Mở cho Phòng Đào tạo & Giảng viên chính chủ) */}
        <div
          style={{
            display: "flex",
            gap: 6,
            alignItems: "center",
            marginLeft: "auto",
            padding: "4px 8px",
            borderRadius: 8,
            background: canReschedule ? "#f0fdfa" : "#f1f5f9",
            border: `1px solid ${canReschedule ? "#99f6e4" : "#cbd5e1"}`,
            opacity: canReschedule ? 1 : 0.65,
          }}
        >
          <span style={{ fontSize: 12.5, fontWeight: 700, color: canReschedule ? "#0f766e" : "#64748b" }}>
            {canReschedule ? "Báo bận (F4):" : "🔒 Báo bận (F4):"}
          </span>
          <select
            value={effectiveBusyLecturer}
            disabled={!canReschedule || role === "lecturer"}
            onChange={(e) => setBusyLecturer(e.target.value)}
            style={{ padding: "5px 6px", borderRadius: 6, border: "1px solid #cbd5e1", fontSize: 12.5 }}
          >
            {lecturers.map((l) => (
              <option key={l} value={l}>{l}</option>
            ))}
          </select>
          <select
            value={busyDay}
            disabled={!canReschedule}
            onChange={(e) => setBusyDay(Number(e.target.value))}
            style={{ padding: "5px 6px", borderRadius: 6, border: "1px solid #cbd5e1", fontSize: 12.5 }}
          >
            {DAY_LABELS.map((label, idx) => (
              <option key={label} value={idx}>{label}</option>
            ))}
          </select>
          <select
            value={busyPeriod}
            disabled={!canReschedule}
            onChange={(e) => setBusyPeriod(Number(e.target.value))}
            style={{ padding: "5px 6px", borderRadius: 6, border: "1px solid #cbd5e1", fontSize: 12.5 }}
          >
            {Array.from({ length: slotsPerDay }).map((_, p) => {
              const m = getSlotTimeMeta(p, slotsPerDay);
              return (
                <option key={p} value={p}>
                  {m.label} ({m.range})
                </option>
              );
            })}
          </select>
          <button
            onClick={handleReschedule}
            disabled={!canReschedule || Object.keys(schedule).length === 0}
            style={lockedBtnStyle(!canReschedule || Object.keys(schedule).length === 0, "#0f766e")}
          >
            Xếp lại cục bộ
          </button>
        </div>
      </div>

      {/* Panel quản lý dữ liệu F1 (chỉ Admin) */}
      {canManageData && showDataPanel && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "2fr 1fr",
            gap: 16,
            padding: 16,
            marginBottom: 14,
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
                <span key={c.id} style={{ padding: "4px 8px", background: "#f1f5f9", borderRadius: 4, fontSize: 12.5, display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <strong>{c.id}</strong> ({c.lecturer}, {c.size} SV)
                  <button onClick={() => setCourses((prev) => prev.filter((x) => x.id !== c.id))} style={{ border: "none", background: "transparent", color: "#dc2626", cursor: "pointer", fontWeight: 700 }}>
                    ×
                  </button>
                </span>
              ))}
            </div>
          </div>

          <div>
            <h3 style={{ marginTop: 0 }}>Phòng học ({rooms.length})</h3>
            <form onSubmit={handleAddRoom} style={{ display: "flex", gap: 6, marginBottom: 10 }}>
              <input placeholder="Mã phòng" value={newRoom.id} onChange={(e) => setNewRoom({ ...newRoom, id: e.target.value })} style={{ padding: 6, width: 90, border: "1px solid #cbd5e1", borderRadius: 4 }} />
              <input type="number" placeholder="Sức chứa" value={newRoom.capacity} onChange={(e) => setNewRoom({ ...newRoom, capacity: Number(e.target.value) })} style={{ padding: 6, width: 80, border: "1px solid #cbd5e1", borderRadius: 4 }} />
              <button type="submit" style={{ padding: "6px 12px", background: "#0284c7", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer" }}>Thêm</button>
            </form>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {rooms.map((r) => (
                <span key={r.id} style={{ padding: "4px 8px", background: "#f1f5f9", borderRadius: 4, fontSize: 12.5, display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <strong>{r.id}</strong> ({r.capacity} chỗ)
                  <button onClick={() => setRooms((prev) => prev.filter((x) => x.id !== r.id))} style={{ border: "none", background: "transparent", color: "#dc2626", cursor: "pointer", fontWeight: 700 }}>
                    ×
                  </button>
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Thẻ chỉ số Admin hoặc thống kê cá nhân GV / SV */}
      {role === "admin" && extMetrics && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(165px, 1fr))", gap: 10, marginBottom: 12 }}>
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
            <div key={card.label} style={{ background: "#fff", border: "1px solid #cbd5e1", borderLeft: `4px solid ${card.color}`, borderRadius: 8, padding: "9px 12px" }}>
              <div style={{ fontSize: 12, color: "#475569" }}>{card.label}</div>
              <div style={{ fontSize: 19, fontWeight: 700, color: card.color, marginTop: 2 }}>{card.value}</div>
            </div>
          ))}
        </div>
      )}

      {(role === "lecturer" || role === "student") && scopedEntries.length > 0 && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(165px, 1fr))", gap: 10, marginBottom: 12 }}>
          {(role === "lecturer"
            ? [
                { label: `Giảng viên phụ trách`, value: selectedLecturer, color: "#0f766e" },
                { label: "Số lớp giảng dạy", value: `${portalStats.count} lớp`, color: "#0284c7" },
                { label: "Tổng sinh viên", value: `${portalStats.totalStudents} SV`, color: "#6d28d9" },
                { label: "Ngày dạy trong tuần", value: `${portalStats.activeDays} ngày`, color: "#1d4ed8" },
                { label: "Số ca chiều muộn", value: `${portalStats.lateCount} ca`, color: portalStats.lateCount > 0 ? "#b45309" : "#15803d" },
              ]
            : [
                { label: "Lớp / Nhóm sinh viên", value: selectedGroup, color: "#1d4ed8" },
                { label: "Số học phần trong kỳ", value: `${portalStats.count} môn`, color: "#0284c7" },
                { label: "Ngày đến trường", value: `${portalStats.activeDays} ngày/tuần`, color: "#0f766e" },
                { label: "Kiểm tra trùng lịch", value: portalStats.conflictCount === 0 ? "0 xung đột" : `${portalStats.conflictCount} trùng`, color: portalStats.conflictCount === 0 ? "#15803d" : "#dc2626" },
              ]
          ).map((card) => (
            <div key={card.label} style={{ background: "#fff", border: "1px solid #cbd5e1", borderLeft: `4px solid ${card.color}`, borderRadius: 8, padding: "9px 12px" }}>
              <div style={{ fontSize: 12, color: "#475569" }}>{card.label}</div>
              <div style={{ fontSize: 18, fontWeight: 700, color: card.color, marginTop: 2 }}>{card.value}</div>
            </div>
          ))}
        </div>
      )}

      {message && (
        <div style={{ padding: "9px 14px", marginBottom: 12, borderRadius: 8, background: "#e2e8f0", fontSize: 13.5 }}>
          {message} {role === "admin" && penalty !== null && `| Phạt mềm hiện tại: ${penalty}`}
        </div>
      )}

      <ScheduleGrid
        schedule={schedule}
        courses={courses}
        rooms={rooms}
        days={days}
        slotsPerDay={slotsPerDay}
        onUpdate={setSchedule}
        role={role}
        selectedLecturer={selectedLecturer}
        selectedGroup={selectedGroup}
        compareAll={compareAll}
      />

      {/* Bảng chi tiết lịch cá nhân (giống cổng đào tạo đại học) */}
      {(role === "lecturer" || role === "student") && scopedEntries.length > 0 && (
        <section style={{ marginTop: 18, background: "#fff", border: "1px solid #cbd5e1", borderRadius: 10, padding: 14 }}>
          <h3 style={{ margin: "0 0 10px 0", fontSize: 15, color: "#1b365d" }}>
            {role === "lecturer"
              ? `Danh sách lớp giảng dạy của ${selectedLecturer} (Múi giờ GMT+7)`
              : `Danh sách học phần của lớp ${selectedGroup} (Múi giờ GMT+7)`}
          </h3>
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
              <thead>
                <tr style={{ background: "#f1f5f9", color: "#0f172a" }}>
                  {["STT", "Mã LHP", "Giảng viên", "Nhóm SV", "Thứ", "Ca học", "Khung giờ (GMT+7)", "Phòng học", "Sĩ số"].map((h) => (
                    <th key={h} style={{ border: "1px solid #cbd5e1", padding: "7px 8px", textAlign: "center" }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {scopedEntries.map(([cid, [s, rid]], idx) => {
                  const c = courses.find((x) => x.id === cid);
                  const d = Math.floor(s / slotsPerDay);
                  const p = s % slotsPerDay;
                  const meta = getSlotTimeMeta(p, slotsPerDay);
                  return (
                    <tr key={cid} style={{ background: idx % 2 === 1 ? "#f8fafc" : "#fff" }}>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px", textAlign: "center" }}>{idx + 1}</td>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px", fontWeight: 700 }}>{cid}</td>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px" }}>{c?.lecturer}</td>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px" }}>{c?.groups.join(", ")}</td>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px", textAlign: "center" }}>{DAY_LABELS[d] ?? `Ngày ${d + 1}`}</td>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px", textAlign: "center" }}>{meta.label} ({meta.periods})</td>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px", textAlign: "center", fontWeight: 600, color: "#1e40af" }}>{meta.range}</td>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px", textAlign: "center", fontWeight: 700 }}>{rid}</td>
                      <td style={{ border: "1px solid #cbd5e1", padding: "6px 8px", textAlign: "center" }}>{c?.size ?? 0} SV</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}
