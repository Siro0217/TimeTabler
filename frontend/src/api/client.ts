const API_URL =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? "http://localhost:8000" : "");

export type ScheduleMap = Record<string, [number, string]>;

export interface CourseIn {
  id: string;
  lecturer: string;
  size: number;
  groups: string[];
  preference?: string;
}

export interface RoomIn {
  id: string;
  capacity: number;
}

export interface ExtensionMetrics {
  total_soft_penalty: number;
  max_lecturer_penalty: number;
  min_lecturer_penalty: number;
  penalty_spread: number;
  penalty_std: number;
  expected_disruption: number;
  fragile_courses: number;
  jain_fairness: number;
  composite_objective?: number;
}

export interface SolveResponse {
  schedule: ScheduleMap;
  soft_penalty: number;
  metrics?: ExtensionMetrics;
  cg_lp_bound?: number;
  num_columns?: number;
}

export async function solveSchedule(payload: {
  courses: CourseIn[];
  rooms: RoomIn[];
  num_slots: number;
  slots_per_day: number;
  sa_iterations: number;
}): Promise<SolveResponse> {
  const res = await fetch(`${API_URL}/api/schedule/solve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail));
  }
  return res.json();
}

export async function solveRobustSchedule(payload: {
  courses: CourseIn[];
  rooms: RoomIn[];
  num_slots: number;
  slots_per_day: number;
  sa_iterations: number;
}): Promise<SolveResponse> {
  const res = await fetch(`${API_URL}/api/schedule/solve-robust`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail));
  }
  return res.json();
}

export async function checkMoveConflict(
  schedule: ScheduleMap,
  course_id: string,
  target_slot: number,
  target_room: string,
  courses?: CourseIn[],
  rooms?: RoomIn[],
  num_slots: number = 36,
  slots_per_day: number = 6
): Promise<{ valid: boolean; errors: string[] }> {
  const res = await fetch(`${API_URL}/api/schedule/check-conflict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      schedule,
      course_id,
      target_slot,
      target_room,
      courses,
      rooms,
      num_slots,
      slots_per_day,
    }),
  });
  return res.json();
}

export async function rescheduleLecturer(
  schedule: ScheduleMap,
  lecturer_id: string,
  busy_slot: number,
  courses?: CourseIn[],
  rooms?: RoomIn[],
  num_slots: number = 36,
  slots_per_day: number = 6
): Promise<{ schedule: ScheduleMap; changed_courses: string[] }> {
  const res = await fetch(`${API_URL}/api/schedule/reschedule`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      schedule,
      lecturer_id,
      busy_slot,
      courses,
      rooms,
      num_slots,
      slots_per_day,
    }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Không thể xếp lại cục bộ.");
  }
  return res.json();
}

export async function exportIcalFile(schedule: ScheduleMap): Promise<void> {
  const res = await fetch(`${API_URL}/api/schedule/export/ical`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(schedule),
  });
  const text = await res.text();
  const blob = new Blob([text], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "timetabler.ics";
  a.click();
  URL.revokeObjectURL(url);
}
export async function importExcelFile(
  file: File
): Promise<{ courses: CourseIn[]; rooms: RoomIn[] }> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_URL}/api/schedule/import/excel`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Không thể đọc tệp Excel.");
  }
  return res.json();
}

export function downloadExcelTemplate(): void {
  window.open(`${API_URL}/api/schedule/template/excel`, "_blank");
}
export async function exportExcelSchedule(
  schedule: ScheduleMap,
  courses: CourseIn[],
  slotsPerDay: number
): Promise<void> {
  const res = await fetch(`${API_URL}/api/schedule/export/excel`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ schedule, courses, slots_per_day: slotsPerDay }),
  });
  if (!res.ok) {
    throw new Error("Không thể xuất tệp Excel.");
  }
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "thoi_khoa_bieu.xlsx";
  a.click();
  window.URL.revokeObjectURL(url);
}
function escapeHtml(str: string): string {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/\u0022/g, "&#34;");
}
export function exportPdfSchedule(
  schedule: ScheduleMap,
  courses: CourseIn[],
  days: number,
  slotsPerDay: number,
  penalty: number | null
): void {
  const dayNames = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"];
  const timeLabelsMap: Record<number, string[]> = {
    7: [
      "07:00 – 08:50", "09:00 – 10:50", "11:00 – 12:50",
      "13:00 – 14:50", "15:00 – 16:50", "17:00 – 18:50", "19:00 – 20:50",
    ],
    6: [
      "07:00 – 08:50", "09:00 – 10:50", "11:00 – 12:50",
      "13:00 – 14:50", "15:00 – 16:50", "17:00 – 18:50",
    ],
    4: ["07:00 – 08:50", "09:00 – 10:50", "13:00 – 14:50", "15:00 – 16:50"],
  };
  const timeLabels = timeLabelsMap[slotsPerDay] ?? [];
  const courseMap = new Map(courses.map((c) => [c.id, c]));

  const grid = new Map<string, { id: string; room: string; lecturer: string; isOnline: boolean }[]>();
  const roomsUsed = new Set<string>();
  let totalScheduled = 0;

  for (const [cid, val] of Object.entries(schedule)) {
    const raw = val as { slot: number; room: string } | [number, string];
    const slot = Array.isArray(raw) ? Number(raw[0]) : Number(raw.slot);
    const room = (Array.isArray(raw) ? String(raw[1]) : String(raw.room)).trim();
    const d = Math.floor(slot / slotsPerDay);
    const p = slot % slotsPerDay;
    const key = `${p}-${d}`;
    const c = courseMap.get(cid);
    const list = grid.get(key) ?? [];
    list.push({
      id: cid,
      room,
      lecturer: c?.lecturer ?? "",
      isOnline: room.toLowerCase().includes("online"),
    });
    grid.set(key, list);
    if (room) roomsUsed.add(room);
    totalScheduled += 1;
  }

  const colCount = Math.min(days, dayNames.length);
  const headerCols = Array.from({ length: colCount })
    .map((_, d) => `<th>${dayNames[d]}</th>`)
    .join("");

  const bodyRows = Array.from({ length: slotsPerDay })
    .map((_, p) => {
      const isEvening = slotsPerDay === 7 && p === 6;
      const tLbl = timeLabels[p] ?? "";
      const cells = Array.from({ length: colCount })
        .map((_, d) => {
          const items = (grid.get(`${p}-${d}`) ?? []).sort((a, b) => a.id.localeCompare(b.id));
          const cards = items
            .map((it) => {
              const cls = isEvening ? "card evening" : it.isOnline ? "card online" : "card";
              return `
                <div class="${cls}">
                  <div class="c-top">
                    <span class="c-id">${escapeHtml(it.id)}</span>
                    <span class="c-room">${escapeHtml(it.room)}</span>
                  </div>
                  ${it.lecturer ? `<div class="c-lec">${escapeHtml(it.lecturer)}</div>` : ""}
                </div>`;
            })
            .join("");
          return `<td class="${isEvening ? "evening-cell" : ""}">${cards}</td>`;
        })
        .join("");

      return `
        <tr>
          <td class="ca-col ${isEvening ? "evening-ca" : ""}">
            <div class="ca-title">Ca ${p + 1}</div>
            ${tLbl ? `<div class="ca-time">${tLbl}</div>` : ""}
            ${isEvening ? `<div class="ca-badge">Ca tối</div>` : ""}
          </td>
          ${cells}
        </tr>`;
    })
    .join("");

  const exportedAt = new Date().toLocaleDateString("vi-VN");
  const html = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>Thoi_Khoa_Bieu_TimeTabler</title>
  <style>
    @page { size: A4 landscape; margin: 7mm; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Arial, sans-serif;
      color: #0f172a;
      background: #fff;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }
    .header {
      background: #1b365d;
      color: #fff;
      padding: 10px 16px;
      border-radius: 6px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 8px;
    }
    .header h1 { margin: 0; font-size: 15pt; letter-spacing: 0.3px; }
    .meta { display: flex; gap: 10px; font-size: 8pt; color: #e2e8f0; }
    .meta span {
      background: rgba(255, 255, 255, 0.14);
      padding: 3px 8px;
      border-radius: 4px;
    }
    table {
      width: 100%;
      table-layout: fixed;
      border-collapse: collapse;
    }
    thead { display: table-header-group; }
    th {
      background: #244775;
      color: #fff;
      font-size: 8.5pt;
      font-weight: 700;
      padding: 6px 4px;
      border: 1px solid #cbd5e1;
      text-align: center;
    }
    th.ca-hdr { width: 64px; }
    td {
      border: 1px solid #cbd5e1;
      padding: 3px;
      vertical-align: top;
      background: #fff;
    }
    td.ca-col {
      width: 64px;
      background: #ebf1f6;
      text-align: center;
      vertical-align: middle;
      padding: 4px 2px;
    }
    .ca-title { font-size: 8.5pt; font-weight: 700; color: #1b365d; }
    .ca-time { font-size: 6.2pt; color: #475569; margin-top: 2px; }
    .ca-badge {
      display: inline-block;
      margin-top: 3px;
      font-size: 5.8pt;
      font-weight: 700;
      color: #92400e;
      background: #fde68a;
      padding: 1px 4px;
      border-radius: 3px;
    }
    td.evening-ca, td.evening-cell { background: #fffbeb; }
    .card {
      background: #f0f6fc;
      border-left: 2.5px solid #2563eb;
      border-radius: 3px;
      padding: 2px 4px;
      margin-bottom: 2.5px;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    .card.online { background: #ecfdf5; border-left-color: #059669; }
    .card.evening { background: #fef3c7; border-left-color: #d97706; }
    .c-top {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 3px;
      line-height: 1.15;
    }
    .c-id { font-size: 6.5pt; font-weight: 700; color: #0f172a; word-break: break-word; }
    .c-room { font-size: 5.8pt; color: #1e40af; font-weight: 600; white-space: nowrap; }
    .card.online .c-room { color: #065f46; }
    .card.evening .c-room { color: #92400e; }
    .c-lec { font-size: 5.8pt; color: #475569; line-height: 1.15; margin-top: 1px; }
    .legend {
      margin-top: 6px;
      font-size: 7pt;
      color: #475569;
      display: flex;
      gap: 14px;
      justify-content: flex-end;
    }
    .dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 2px;
      margin-right: 4px;
      vertical-align: middle;
    }
  </style>
</head>
<body>
  <div class="header">
    <h1>THỜI KHÓA BIỂU HỌC KỲ — TIMETABLER</h1>
    <div class="meta">
      <span>${totalScheduled} lớp</span>
      <span>${roomsUsed.size} phòng</span>
      ${penalty !== null ? `<span>Phạt mềm: ${penalty}</span>` : ""}
      <span>Ngày xuất: ${exportedAt}</span>
    </div>
  </div>
  <table>
    <thead>
      <tr>
        <th class="ca-hdr">Ca học</th>
        ${headerCols}
      </tr>
    </thead>
    <tbody>
      ${bodyRows}
    </tbody>
  </table>
  <div class="legend">
    <span><i class="dot" style="background:#2563eb"></i>Phòng trực tiếp</span>
    <span><i class="dot" style="background:#059669"></i>Phòng Online</span>
    ${slotsPerDay === 7 ? `<span><i class="dot" style="background:#d97706"></i>Ca tối</span>` : ""}
  </div>
  <script>
    window.onload = function() {
      setTimeout(function() { window.print(); }, 150);
    };
  </script>
</body>
</html>`;

  const win = window.open("", "_blank");
  if (!win) {
    alert("Trình duyệt đang chặn cửa sổ bật lên (pop-up). Hãy cho phép pop-up rồi bấm lại Xuất PDF.");
    return;
  }
  win.document.open();
  win.document.write(html);
  win.document.close();
}