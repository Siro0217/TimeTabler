# TimeTabler — Hệ thống Xếp Thời Khóa Biểu Học Kỳ

**TimeTabler** là hệ thống xếp thời khóa biểu tự động cho bậc đại học, kết hợp giao diện web trực quan (React + TypeScript) với lõi tối ưu hóa tổ hợp (Python + FastAPI). Hệ thống hỗ trợ dữ liệu thực tế quy mô lớn (bộ dữ liệu VJU gồm **368 lớp học phần, 55 phòng học, 42 ca/tuần**).

## Tính năng chính (F1 – F5)

* **F1 — Nhập & Quản lý dữ liệu:**
  * Nhập dữ liệu từ Excel (`.xlsx`) hỗ trợ đồng thời **2 định dạng**: tệp mẫu chuẩn 2 sheet (`Courses`, `Rooms`) và tệp dữ liệu tổng hợp VJU (`Du_lieu_Lop_hoc_phan`, `Tap_Phong_P`, `Tập nhóm SV K(l)`, `Nguyện vọng GV`).
  * Tải tệp Excel mẫu trực tiếp từ giao diện; thêm/xóa thủ công từng lớp học phần và phòng học.

* **F2 — Xếp lịch tự động:**
  * Giải bài toán xếp lịch thỏa mãn **100% ràng buộc cứng** (không trùng giảng viên, không trùng nhóm sinh viên, không trùng phòng, đảm bảo sức chứa $n_\ell \le \text{cap}(p_\ell)$) và cực tiểu hóa hàm phạt mềm (tránh dạy quá 3 ca liên tiếp, hạn chế ca tối, đáp ứng nguyện vọng giảng viên).

* **F3 — Trực quan hóa & Lọc thời khóa biểu:**
  * Hiển thị dạng lưới tuần chuẩn **42 ca** (Thứ 2 – Thứ 7 $\times$ 7 ca/ngày, phân biệt rõ Ca tối và phòng Online).
  * Bộ lọc xem lịch theo Toàn trường, Giảng viên, Phòng học hoặc Nhóm sinh viên; hỗ trợ nút **Xóa TKB** để làm mới nhanh.

* **F4 — Xếp lại cục bộ khi có biến động:**
  * Cho phép báo bận theo **Giảng viên + Thứ + Ca** và tự động điều chỉnh lịch cục bộ mà không phá vỡ các ràng buộc cứng.

* **F5 — Xuất lịch đa định dạng:**
  * **iCalendar (`.ics`):** Nhập trực tiếp vào Google Calendar, Outlook, Apple Calendar.
  * **Excel (`.xlsx`):** Xuất tệp báo cáo chuyên nghiệp gồm 3 sheet (`Lich_Tuan`, `Danh_Sach_Lop`, `Thong_Ke`) kèm biểu đồ cột và định dạng in khổ ngang.
  * **PDF:** Bản in khổ A4 ngang sắc nét, loại bỏ các thành phần thừa của giao diện web và giữ nguyên mã màu phân loại phòng/ca.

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

## Ghi chú khi xuất PDF

Khi bấm **Xuất PDF** trên giao diện web, trong hộp thoại in của trình duyệt hãy chọn:

* **Bỏ tích** *Đầu trang và chân trang (Headers and footers)* để ẩn đường dẫn `localhost:5173`.
* **Tích chọn** *Đồ họa nền (Background graphics)* để giữ nguyên màu tiêu đề và thẻ lớp học phần.