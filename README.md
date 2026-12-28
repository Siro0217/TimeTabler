# TimeTabler — Hệ thống Xếp Thời Khóa Biểu Học Kỳ

> **🌐 Truy cập trực tuyến (Live Demo):** **[https://timetable-vju.vercel.app](https://timetable-vju.vercel.app)** *(Full-stack React PWA + FastAPI Serverless trên Vercel — bấm **Nạp dữ liệu mẫu (18 lớp)** để dùng thử ngay!)*

**TimeTabler** là hệ thống xếp thời khóa biểu tự động cho bậc đại học, kết hợp giao diện web trực quan (React + TypeScript) với lõi tối ưu hóa tổ hợp (Python + FastAPI). Hệ thống hỗ trợ dữ liệu thực tế quy mô lớn (bộ dữ liệu VJU gồm **368 lớp học phần, 55 phòng học, 42 ca/tuần**).

## Tính năng chính (F1 – F5) & Phần mở rộng

* **Nạp dữ liệu mẫu 1 chạm:** Bấm **Nạp dữ liệu mẫu (18 lớp)** trên thanh công cụ để trải nghiệm ngay toàn bộ tính năng mà không cần chuẩn bị file Excel.

* **F1 — Nhập & Quản lý dữ liệu:**
  * Nhập dữ liệu từ Excel (`.xlsx`) hỗ trợ đồng thời **2 định dạng**: tệp mẫu chuẩn 2 sheet (`Courses`, `Rooms`) và tệp dữ liệu tổng hợp VJU (`Du_lieu_Lop_hoc_phan`, `Tap_Phong_P`, `Tập nhóm SV K(l)`, `Nguyện vọng GV`).
  * Tải tệp Excel mẫu trực tiếp từ giao diện; thêm/xóa thủ công từng lớp học phần và phòng học.

* **F2 — Xếp lịch tự động:**
  * Giải bài toán xếp lịch thỏa mãn **100% ràng buộc cứng** (không trùng giảng viên, không trùng nhóm sinh viên, không trùng phòng, đảm bảo sức chứa $n_\ell \le \text{cap}(p_\ell)$) và cực tiểu hóa hàm phạt mềm (tránh dạy quá 3 ca liên tiếp, hạn chế ca tối, đáp ứng nguyện vọng giảng viên).

* **F3 — Trực quan hóa, Khung giờ chuẩn ĐH (GMT+7) & Phân quyền cổng thông tin:**
  * Hiển thị dạng lưới tuần chuẩn đại học kèm **mốc giờ chi tiết và múi giờ `GMT+7 (Asia/Ho_Chi_Minh)`** (`Ca 1: 07:00–08:50` … `Ca 6: 17:00–18:50`, tiết & buổi).
  * Hai bộ chọn **`Giảng viên`** và **`Sinh viên`** riêng biệt (cạnh chế độ **Phòng Đào tạo**), tự động phân bổ quyền chức năng:
    * **Phòng Đào tạo:** toàn quyền F1–F5, mở rộng & kéo–thả mọi lớp.
    * **Giảng viên:** xem lịch dạy cá nhân, báo bận F4 chính chủ, kéo–thả đề xuất đổi lớp phụ trách, xuất lịch dạy cá nhân (khóa F1, F2, Xóa TKB và báo bận thay GV khác).
    * **Sinh viên:** chế độ chỉ đọc (`read-only`), tra cứu TKB theo lớp/phòng/GV, xem bảng học phần và xuất lịch học cá nhân (khóa sửa lịch, F1, F2, F4).

* **F4 — Xếp lại cục bộ khi có biến động:**
  * Cho phép báo bận theo **Giảng viên + Thứ + Ca** và tự động điều chỉnh lịch cục bộ mà không phá vỡ các ràng buộc cứng.

* **F5 — Xuất lịch đa định dạng:**
  * **iCalendar (`.ics`):** Nhập trực tiếp vào Google Calendar, Outlook, Apple Calendar.
  * **Excel (`.xlsx`):** Xuất tệp báo cáo chuyên nghiệp gồm 3 sheet (`Lich_Tuan`, `Danh_Sach_Lop`, `Thong_Ke`) kèm biểu đồ cột và định dạng in khổ ngang.
  * **PDF:** Bản in khổ A4 ngang sắc nét, loại bỏ các thành phần thừa của giao diện web và giữ nguyên mã màu phân loại phòng/ca.

* **Phần mở rộng (Branch-and-Price & Bền vững công bằng):**
  * **Sinh cột & Nhánh–giá (`extensions.py`):** giải nới lỏng LP Set Covering trên mẫu ca khả thi thỏa Hall (OR-Tools GLOP), phân nhánh Ryan–Foster, kèm cận dưới sức chứa chuồng bồ câu (chứng nhận `comp01` vô nghiệm ngay từ cận `32 > 30` ca) và API `POST /api/schedule/bounds`.
  * **Xếp lịch bền vững & đa mục tiêu công bằng:** tối ưu đồng thời tổng phạt mềm, phạt cực đại trên mỗi giảng viên (`max_g Π_g`), chỉ số công bằng **Jain**, và kỳ vọng số thay đổi `E[Δ]` khi giảng viên vắng đột xuất qua nút **Xếp lịch Bền vững & Sinh cột (Mở rộng)** (`POST /api/schedule/solve-robust`).
  * **Cải tiến F4 giữ phòng:** ưu tiên xếp vào phòng trống nhỏ nhất đủ sức chứa ở ca đích để chỉ đổi đúng 1 lớp khi có thể.

## Kiến trúc thư mục

```text
TimeTabler/
├── .github/                      # Cấu hình GitHub Actions CI
├── backend/                      # FastAPI Backend (cổng 8000)
│   └── app/
│       ├── routers/
│       │   └── schedule.py       # API xếp lịch, báo bận, nhập/xuất Excel & iCal
│       └── schemas.py            # Định nghĩa dữ liệu Pydantic
├── core/                         # Lõi thuật toán xếp thời khóa biểu (SA, đồ thị, phân phòng)
├── frontend/                     # Giao diện React + Vite + TypeScript (cổng 5173)
│   ├── src/
│   │   ├── api/
│   │   │   └── client.ts         # Gọi API Backend & xuất PDF
│   │   ├── components/
│   │   │   └── ScheduleGrid.tsx  # Lưới hiển thị thời khóa biểu
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── vite-env.d.ts
│   ├── Dockerfile
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── proofs/                       # Tài liệu chứng minh toán học & phân tích (T1–T6)
├── scripts/                      # Các script hỗ trợ / tạo dữ liệu kiểm thử
├── docker-compose.yml            # Cấu hình chạy đồng bộ Backend + Frontend
└── README.md
```

## Cơ sở toán học & Thuật toán (T1 – T6)

* **T1:** Phân tích kích thước không gian tìm kiếm $(|S||P|)^{|L|}$ và ước lượng thu hẹp theo từng loại ràng buộc cứng.
* **T2:** Quay lui (Backtracking) kết hợp **MRV**, **bậc lớn nhất (Degree Heuristic)** và **Kiểm tra tiến (Forward Checking)** kèm chứng minh tính đầy đủ.
* **T3:** Tô màu đồ thị tham lam **Welsh–Powell** và **DSATUR**; chứng minh cận sắc số $\omega(G) \le \chi(G) \le \Delta(G) + 1$ (trên bộ dữ liệu VJU: $27 \le \chi(G) \le 31$).
* **T4:** Chứng minh bài toán xếp lịch với $\le k$ ca là **NP-đầy đủ** ($\forall k \ge 3$) và chứng minh thuật toán **phân phòng tham lam** là tối ưu dựa trên Định lý Hall với lân cận lồng nhau.
* **T5:** Mô hình Quy hoạch nguyên (ILP) với biến $x_{\ell s p} \in \{0, 1\}$, chứng minh nới lỏng LP chuẩn bằng $2$ và cải thiện cận dưới bằng bất đẳng thức Clique.
* **T6:** Tối ưu ràng buộc mềm bằng **Luyện kim mô phỏng (Simulated Annealing)** với lân cận **chuỗi Kempe** và đổi phòng; đánh giá gia tăng hàm phạt $\Delta \Pi$ trong thời gian tỷ lệ với bậc đỉnh $O(\deg_G(\ell))$.

## Hướng dẫn cài đặt & Chạy ứng dụng

### Yêu cầu hệ thống

* **Python** $\ge 3.10$ và công cụ quản lý gói [**uv**](https://docs.astral.sh/uv/)
* **Node.js** $\ge 18$ và **npm**

### 1. Chạy Backend (FastAPI — cổng `8000`)

Mở Terminal thứ nhất tại thư mục gốc `TimeTabler`:

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

Kiểm tra tài liệu API tại: `http://localhost:8000/docs`

### 2. Chạy Frontend (React + Vite — cổng `5173`)

Mở Terminal thứ hai tại thư mục gốc `TimeTabler`:

```bash
cd frontend
npm install
npm run dev
```

Truy cập ứng dụng tại: `http://localhost:5173`

## Hướng dẫn Host / Triển khai Web trực tuyến

Kho mã nguồn đã được cấu hình sẵn để chạy full-stack (Frontend PWA + FastAPI Backend serverless không trạng thái) trên Vercel, Cloudflare Pages hoặc Docker Compose.

### Cách 1: Triển khai lên Vercel (Khuyến nghị — chạy đủ cả Frontend + Backend trên cùng tên miền)

Repository đã tích hợp sẵn `vercel.json`, `api/index.py` và `requirements.txt`.

1. **Qua giao diện Web Vercel (1-click Import):**
   * Truy cập https://vercel.com/new và đăng nhập bằng GitHub.
   * Chọn repository `Siro0217/TimeTabler`.
   * Đặt **Project Name** bắt đầu bằng `timetable` (ví dụ `timetable` hoặc `timetable-vju`) để nhận URL dạng `https://timetable.vercel.app` hoặc `https://timetable-vju.vercel.app`.
   * Giữ nguyên Framework Preset (**Other**) vì `vercel.json` đã cấu hình sẵn `buildCommand` (`frontend/dist`) và rewrite `/api/*` → `/api/index.py`.
   * Bấm **Deploy**.
2. **Qua dòng lệnh CLI:**
   ```bash
   npx vercel login
   npx vercel --prod --name timetable
   ```
   *(Nếu tên `timetable` đã được dùng toàn cầu, Vercel sẽ cấp URL dạng `https://timetable-<scope>.vercel.app` hoặc bạn đặt tên `timetable-vju`.)*

### Cách 2: Triển khai Frontend lên Cloudflare Pages

```bash
cd frontend
npm install
# Đặt VITE_API_URL trỏ tới URL backend FastAPI đã triển khai (ví dụ Render/Railway/Vercel)
$env:VITE_API_URL="https://timetable-api.example.com"
npm run build
npx wrangler login
npx wrangler pages deploy dist --project-name=timetable
```

Sau khi deploy, ứng dụng có URL dạng `https://timetable.pages.dev` (hoặc `https://timetable-<hash>.pages.dev`). Để phơi bày backend cục bộ nhanh khi thuyết trình, có thể chạy:

```bash
cloudflared tunnel --url http://localhost:8000
```

### Cách 3: Triển khai bằng Docker Compose

```bash
docker compose up --build -d
```

* Giao diện Web: `http://localhost:5173`
* Backend API / Swagger Docs: `http://localhost:8000/docs`

## Ghi chú khi xuất PDF

Khi bấm **Xuất PDF** trên giao diện web, trong hộp thoại in của trình duyệt hãy chọn:

* **Bỏ tích** *Đầu trang và chân trang (Headers and footers)* để ẩn đường dẫn `localhost:5173`.
* **Tích chọn** *Đồ họa nền (Background graphics)* để giữ nguyên màu tiêu đề và thẻ lớp học phần.