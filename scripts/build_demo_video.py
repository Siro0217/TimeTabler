"""Tạo ảnh ui_4_filter_conflict_f3.png (lọc GV + cảnh báo xung đột) và dựng Demo_TimeTabler.mp4 (35s H.264)."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import time
import urllib.request

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

REPO = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\TimeTabler")
OUT_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\TimeTabler_report")
FIGS = OUT_DIR / "figs"
PYTHON = r"C:\Users\Admin\.gemini\antigravity\scratch\venv-tt\Scripts\python.exe"


def wait_port(url: str, timeout: float = 20.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(url, timeout=2):
                return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError(f"Timeout waiting for {url}")


def capture_ui4_conflict() -> None:
    env_be = dict(os.environ)
    env_be["PYTHONPATH"] = str(REPO / "core")
    be = subprocess.Popen(
        [PYTHON, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(REPO / "backend"),
        env=env_be,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fe = subprocess.Popen(
        ["cmd", "/c", "npx", "vite", "--host", "127.0.0.1", "--port", "5173"],
        cwd=str(REPO / "frontend"),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        wait_port("http://127.0.0.1:8000/health")
        wait_port("http://127.0.0.1:5173/")
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.goto("http://127.0.0.1:5173/", wait_until="networkidle")
            page.get_by_role("button", name="Nạp dữ liệu mẫu (18 lớp)").click()
            page.get_by_role("button", name="Xếp lịch tự động (F2)").click()
            page.wait_for_selector("text=Xếp lịch thành công", timeout=20000)

            # Kích hoạt dragstart trên CS101 rồi đợi React commit state trước khi drop vào CS102
            page.evaluate(
                """() => {
                    window._dt = new DataTransfer();
                    const cards = Array.from(document.querySelectorAll('[draggable="true"]'));
                    const src = cards.find(c => c.textContent && c.textContent.includes('CS101'));
                    if (src) src.dispatchEvent(new DragEvent('dragstart', { bubbles: true, dataTransfer: window._dt }));
                }"""
            )
            page.wait_for_timeout(250)
            page.evaluate(
                """() => {
                    const cards = Array.from(document.querySelectorAll('[draggable="true"]'));
                    const dst = cards.find(c => c.textContent && c.textContent.includes('CS102'));
                    if (dst) {
                        const td = dst.closest('td');
                        td.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: window._dt }));
                        td.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: window._dt }));
                    }
                }"""
            )
            page.wait_for_selector("text=Xung đột", timeout=5000)
            page.wait_for_timeout(300)
            page.screenshot(path=str(FIGS / "ui_4_filter_conflict_f3.png"), full_page=False)
            print("Captured ui_4_filter_conflict_f3.png with live conflict banner!", flush=True)
            browser.close()
    finally:
        be.terminate()
        fe.terminate()
        for proc in (be, fe):
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


def make_caption_frame(src_path: Path, dst_path: Path, step_title: str, subtitle: str) -> None:
    img = Image.open(src_path).convert("RGBA")
    img = img.resize((1280, 720), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Bottom banner bar
    draw.rounded_rectangle([(40, 622), (1240, 704)], radius=16, fill=(15, 23, 42, 232), outline=(56, 189, 248, 210), width=2)
    try:
        f_title = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 22)
        f_sub = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 16)
    except Exception:
        f_title = ImageFont.load_default()
        f_sub = ImageFont.load_default()

    draw.text((68, 634), step_title, font=f_title, fill=(125, 211, 252, 255))
    draw.text((68, 666), subtitle, font=f_sub, fill=(241, 245, 249, 255))

    out = Image.alpha_composite(img, overlay).convert("RGB")
    out.save(dst_path, "PNG")


def make_cover_frame(dst_path: Path, title: str, subtitle: str, footer: str) -> None:
    img = Image.new("RGB", (1280, 720), (27, 54, 93))
    draw = ImageDraw.Draw(img)
    draw.rectangle([(0, 692), (1280, 720)], fill=(2, 132, 199))
    logo_path = FIGS / "vju_logo.png"
    if logo_path.exists():
        logo = Image.open(logo_path).convert("RGBA").resize((140, 140), Image.Resampling.LANCZOS)
        img.paste(logo, (570, 95), logo)
    try:
        f_big = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 46)
        f_sub = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 23)
        f_ft = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 18)
    except Exception:
        f_big = f_sub = f_ft = ImageFont.load_default()
    draw.text((640, 310), title, font=f_big, fill=(255, 255, 255), anchor="mm")
    draw.text((640, 385), subtitle, font=f_sub, fill=(186, 230, 253), anchor="mm")
    draw.text((640, 560), footer, font=f_ft, fill=(226, 232, 240), anchor="mm")
    img.save(dst_path, "PNG")


def build_demo_video() -> None:
    tmp = OUT_DIR / "demo_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    slides = [
        (tmp / "f0.png", 4.0),
        (tmp / "f1.png", 5.0),
        (tmp / "f2.png", 5.5),
        (tmp / "f3.png", 5.5),
        (tmp / "f4.png", 5.5),
        (tmp / "f5.png", 5.5),
        (tmp / "f6.png", 4.0),
    ]
    make_cover_frame(
        tmp / "f0.png",
        "TIMETABLER — DEMO SẢN PHẨM",
        "Hệ thống xếp thời khóa biểu học kỳ (Đề tài 12 — Toán rời rạc, VJU)",
        "F1–F5  •  Backtracking MRV+FC  •  SA Kempe  •  Lean 4  •  Branch-and-Price",
    )
    make_caption_frame(
        FIGS / "ui_1_data_f1.png", tmp / "f1.png",
        "Bước 1/5 — F1: Nhập & Quản lý dữ liệu",
        "Nạp dữ liệu mẫu 18 lớp, 5 phòng (hoặc import Excel 2 định dạng Courses/Rooms & VJU) kèm tiền kiểm tra mâu thuẫn.",
    )
    make_caption_frame(
        FIGS / "ui_2_solved_f2.png", tmp / "f2.png",
        "Bước 2/5 — F2: Xếp lịch tự động (Backtracking MRV+FC + SA chuỗi Kempe)",
        "Xếp thành công 18/18 lớp, 0 vi phạm cứng, phạt mềm tổng = 0, Jain fairness = 1.0, chỉ số lớp mong manh = 0.",
    )
    make_caption_frame(
        FIGS / "ui_3_extensions.png", tmp / "f3.png",
        "Bước 3/5 — Mở rộng: Bền vững, Công bằng & Cận LP Sinh cột (Branch-and-Price)",
        "Hiển thị đầy đủ Max phạt/GV = 0, Kỳ vọng xáo trộn E[Δ] = 0.9 và Cận LP Sinh cột (31 cột) = 5.",
    )
    make_caption_frame(
        FIGS / "ui_4_filter_conflict_f3.png", tmp / "f4.png",
        "Bước 4/5 — F3 & N4: Lọc lịch đa chế độ & Kéo–thả kiểm tra xung đột (< 100 ms)",
        "Hệ thống phát hiện ngay xung đột giảng viên/nhóm SV/phòng khi kéo lớp CS101 vào ô trùng GV_An.",
    )
    make_caption_frame(
        FIGS / "ui_5_reschedule_f4.png", tmp / "f5.png",
        "Bước 5/5 — F4: Báo bận giảng viên & Xếp lại cục bộ ưu tiên giữ phòng",
        "Dời đúng 1 lớp bị ảnh hưởng (CS103) sang ca mới trong 6.4 ms, không xáo trộn phòng của các lớp khác!",
    )
    make_cover_frame(
        tmp / "f6.png",
        "KẾT QUẢ KIỂM CHỨNG & THỰC NGHIỆM",
        "4/4 GitHub Actions CI Xanh  •  Branch Coverage 86.11%  •  Lean 4 (0 sorry)",
        "21 bộ ITC 2007 Track 3  •  368 lớp / 55 phòng / 42 ca (BT 0.017s, SA 0.30s, F4 0.04ms)",
    )

    list_file = tmp / "concat.txt"
    lines = []
    for path, dur in slides:
        lines.append(f"file '{path.as_posix()}'")
        lines.append(f"duration {dur}")
    lines.append(f"file '{slides[-1][0].as_posix()}'")
    list_file.write_text("\n".join(lines), encoding="utf-8")

    dst_mp4 = OUT_DIR / "Demo_TimeTabler.mp4"
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(list_file),
            "-vf", "fps=25,format=yuv420p",
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "22",
            "-movflags", "+faststart",
            str(dst_mp4),
        ],
        check=True,
    )
    print(f"Built MP4 demo: {dst_mp4} ({dst_mp4.stat().st_size} bytes, ~35s)", flush=True)


if __name__ == "__main__":
    capture_ui4_conflict()
    build_demo_video()
