"""Tạo báo cáo bài tập lớn theo đúng format & bố cục 9 chương của PDF mẫu VJU (CalcTree)."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import List, Sequence

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

REPO = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\TimeTabler")
OUT_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\TimeTabler_report")
FIGS = OUT_DIR / "figs"
OUT_DOCX = OUT_DIR / "BaoCao_TimeTabler_VJU.docx"

NAVY_HEX = "1F3864"
BLUE_HEX = "2E5597"
BORDER_HEX = "808080"
ZEBRA_HEX = "F4F7FC"

NAVY_RGB = RGBColor(0x1F, 0x38, 0x64)
BLUE_RGB = RGBColor(0x2E, 0x55, 0x97)
TEXT_RGB = RGBColor(0x00, 0x00, 0x00)
MUTED_RGB = RGBColor(0x47, 0x55, 0x69)

FONT_MAIN = "Times New Roman"
FONT_MONO = "Consolas"


def set_run_font(run, name: str = FONT_MAIN, size: float = 13.5, bold: bool = False, italic: bool = False, underline: bool = False, color: RGBColor = TEXT_RGB) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfonts.set(qn(f"w:{attr}"), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    run.font.color.rgb = color


def set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_table_borders(table, color: str = BORDER_HEX, sz: str = "4") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_cover_double_border(section) -> None:
    sectPr = section._sectPr
    pgBorders = parse_xml(
        f'<w:pgBorders {nsdecls("w")} w:offsetFrom="page">'
        f'<w:top w:val="double" w:sz="24" w:space="24" w:color="000080"/>'
        f'<w:left w:val="double" w:sz="24" w:space="24" w:color="000080"/>'
        f'<w:bottom w:val="double" w:sz="24" w:space="24" w:color="000080"/>'
        f'<w:right w:val="double" w:sz="24" w:space="24" w:color="000080"/>'
        f'</w:pgBorders>'
    )
    sectPr.append(pgBorders)


def remove_page_borders(section) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgBorders")):
        sectPr.remove(old)


def set_page_number_start(section, start: int = 2) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    pgNum = parse_xml(f'<w:pgNumType {nsdecls("w")} w:start="{start}"/>')
    sectPr.append(pgNum)


def add_page_number_footer(section) -> None:
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run()
    set_run_font(r, size=11, color=TEXT_RGB)
    fld_begin = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instr = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>')
    fld_sep = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    fld_end = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    r._r.extend([fld_begin, instr, fld_sep, fld_end])


def add_toc_field(doc: Document) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run()
    set_run_font(r, size=12)
    fld_begin = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instr = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> TOC \\o "1-2" \\h \\z \\u </w:instrText>')
    fld_sep = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    placeholder = parse_xml(f'<w:t {nsdecls("w")}>[Cập nhật mục lục trong Word]</w:t>')
    fld_end = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    r._r.extend([fld_begin, instr, fld_sep, placeholder, fld_end])


def add_chapter_heading(doc: Document, text: str, page_break: bool = True, center: bool = False) -> None:
    if page_break:
        doc.add_page_break()
    p = doc.add_heading(level=1)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size=16, bold=True, color=NAVY_RGB)


def add_section_heading(doc: Document, text: str) -> None:
    p = doc.add_heading(level=2)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size=13.5, bold=True, color=BLUE_RGB)


def add_body(doc: Document, text: str, indent: bool = True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after: float = 5.5) -> None:
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Cm(1.0)
    r = p.add_run(text)
    set_run_font(r, size=13, color=TEXT_RGB)


def add_formula(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(text)
    set_run_font(r, size=12.5, bold=True, italic=False, color=NAVY_RGB)


def add_bullet(doc: Document, text: str, bold_prefix: str = "") -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Cm(1.0)
    p.paragraph_format.first_line_indent = Cm(-0.45)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(3.5)
    rb = p.add_run("•  ")
    set_run_font(rb, size=13, bold=True, color=NAVY_RGB)
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        set_run_font(rp, size=13, bold=True, color=TEXT_RGB)
    r = p.add_run(text)
    set_run_font(r, size=13, color=TEXT_RGB)


def add_code_block(doc: Document, code: str) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_shading(cell, "F1F5F9")
    set_table_borders(tbl, color="CBD5E1", sz="6")
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.08
    r = p.add_run(code.strip("\n"))
    set_run_font(r, name=FONT_MONO, size=9.2, color=RGBColor(0x0F, 0x17, 0x2A))
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_styled_table(
    doc: Document,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    col_widths_cm: Sequence[float] | None = None,
    font_size: float = 11.0,
    align_cols: Sequence[str] | None = None,
) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, color=BORDER_HEX, sz="4")

    # Repeat header row across pages
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))

    for j, h in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        if col_widths_cm:
            cell.width = Cm(col_widths_cm[j])
        set_cell_shading(cell, NAVY_HEX)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(h)
        set_run_font(r, size=font_size, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))

    for i, row in enumerate(rows):
        bg = ZEBRA_HEX if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row):
            cell = tbl.rows[i + 1].cells[j]
            if col_widths_cm:
                cell.width = Cm(col_widths_cm[j])
            set_cell_shading(cell, bg)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            al = align_cols[j] if align_cols else ("left" if j == 0 else "left")
            p.alignment = (
                WD_ALIGN_PARAGRAPH.CENTER if al == "c"
                else WD_ALIGN_PARAGRAPH.RIGHT if al == "r"
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.05
            r = p.add_run(str(val))
            set_run_font(r, size=font_size - 0.5, bold=(j == 0 and len(headers) <= 3), color=TEXT_RGB)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_figure(doc: Document, img_path: Path, caption: str, width_cm: float = 15.2) -> None:
    if not img_path.exists():
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(img_path), width=Cm(width_cm))

    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(8)
    cr = cp.add_run(caption)
    set_run_font(cr, size=11, italic=True, color=MUTED_RGB)


def configure_a4(section, top: float = 2.2, bottom: float = 2.2, left: float = 2.8, right: float = 2.0) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(top)
    section.bottom_margin = Cm(bottom)
    section.left_margin = Cm(left)
    section.right_margin = Cm(right)


def main() -> None:
    synth = json.loads((REPO / "results" / "synthetic_results.json").read_text(encoding="utf-8"))
    ext_path = REPO / "results" / "extensions_results.json"
    ext = json.loads(ext_path.read_text(encoding="utf-8")) if ext_path.exists() else {"bounds": [], "robust_fair": []}
    with (REPO / "results" / "itc2007_benchmark.csv").open(encoding="utf-8") as f:
        itc_rows = list(csv.DictReader(f))

    n_bt_ok = sum(1 for r in itc_rows if r["bt_feasible"] == "1")
    n_cp_ok = sum(1 for r in itc_rows if r["cpsat_status"] in ("OPTIMAL", "FEASIBLE"))
    n_cp_opt = sum(1 for r in itc_rows if r["cpsat_status"] == "OPTIMAL")
    n_exact_chi = sum(1 for r in itc_rows if r["clique_lb"] == r["dsatur_colors"])

    doc = Document()

    # Configure Heading styles so Word TOC picks them cleanly
    for lvl, fsize, color in ((1, 16, NAVY_RGB), (2, 13.5, BLUE_RGB)):
        st = doc.styles[f"Heading {lvl}"]
        st.font.name = FONT_MAIN
        st.font.size = Pt(fsize)
        st.font.bold = True
        st.font.color.rgb = color

    # ================= SECTION 1: COVER PAGE =================
    s1 = doc.sections[0]
    configure_a4(s1, top=2.4, bottom=2.4, left=2.5, right=2.5)
    set_cover_double_border(s1)

    def cover_line(text: str, size: float = 13.5, bold: bool = True, italic: bool = False, underline: bool = False, space_after: float = 3, space_before: float = 0, align=WD_ALIGN_PARAGRAPH.CENTER):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.2
        r = p.add_run(text)
        set_run_font(r, size=size, bold=bold, italic=italic, underline=underline, color=TEXT_RGB)
        return p

    cover_line("ĐẠI HỌC QUỐC GIA HÀ NỘI", size=14, bold=True, space_before=6)
    cover_line("TRƯỜNG ĐẠI HỌC VIỆT NHẬT", size=14, bold=True)
    cover_line("KHOA: KHOA HỌC VÀ KỸ THUẬT TIÊN TIẾN", size=13, bold=True)
    cover_line("---------------------*****--------------------", size=12, bold=True, space_after=18)

    logo_path = FIGS / "vju_logo.png"
    if logo_path.exists():
        lp = doc.add_paragraph()
        lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        lp.paragraph_format.space_before = Pt(4)
        lp.paragraph_format.space_after = Pt(16)
        lp.add_run().add_picture(str(logo_path), width=Cm(4.0))

    cover_line("BÁO CÁO BÀI TẬP LỚN KẾT THÚC HỌC PHẦN", size=15.5, bold=True, space_before=10, space_after=4)
    cover_line("TOÁN RỜI RẠC", size=18, bold=True, space_after=20)

    cover_line("ĐỀ TÀI 12:", size=14, bold=True, italic=True, underline=True, space_after=6)
    cover_line("TIMETABLER", size=17, bold=True, space_after=4)
    cover_line("HỆ THỐNG XẾP THỜI KHÓA BIỂU HỌC KỲ", size=15.5, bold=True, space_after=28)

    p_gvhd = doc.add_paragraph()
    p_gvhd.paragraph_format.left_indent = Cm(1.5)
    p_gvhd.paragraph_format.space_after = Pt(14)
    r1 = p_gvhd.add_run("Giảng viên hướng dẫn: ")
    set_run_font(r1, size=13.5, bold=True)
    r2 = p_gvhd.add_run("TS. PHẠM VĂN KHÁNH")
    set_run_font(r2, size=13.5, bold=True)

    p_sv = doc.add_paragraph()
    p_sv.paragraph_format.left_indent = Cm(1.5)
    p_sv.paragraph_format.space_after = Pt(4)
    rs = p_sv.add_run("Sinh viên thực hiện:  NHÓM [..]")
    set_run_font(rs, size=13.5, bold=True)

    for idx in range(1, 5):
        pm = doc.add_paragraph()
        pm.paragraph_format.left_indent = Cm(5.2)
        pm.paragraph_format.space_after = Pt(3)
        rm = pm.add_run(f"[HỌ VÀ TÊN SINH VIÊN {idx}]    -  [MSSV {idx}]")
        set_run_font(rm, size=12.5, bold=True)

    cover_line("HÀ NỘI, 2026", size=12.5, bold=True, space_before=36)

    # ================= SECTION 2: MAIN BODY =================
    s2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_a4(s2, top=2.2, bottom=2.2, left=2.8, right=2.0)
    remove_page_borders(s2)
    set_page_number_start(s2, 2)
    add_page_number_footer(s2)

    # ---------- LỜI MỞ ĐẦU ----------
    add_chapter_heading(doc, "LỜI MỞ ĐẦU", page_break=False, center=True)
    add_body(
        doc,
        "Trong môn Toán rời rạc, nhóm được học về nguyên lý đếm, thuật toán quay lui, tối ưu tổ hợp và lý thuyết tô màu đồ thị. "
        "Những kiến thức này không chỉ mang ý nghĩa lý thuyết mà còn là nền tảng trực tiếp để giải quyết các bài toán lập lịch quy mô lớn "
        "trong nhà trường và doanh nghiệp.",
    )
    add_body(
        doc,
        "Từ kiến thức đó, nhóm thực hiện Đề tài 12: TimeTabler – hệ thống web xếp thời khóa biểu học kỳ tự động. Hệ thống cho phép nhập "
        "dữ liệu lớp học phần, giảng viên và phòng học từ Excel; tự động xếp lịch thỏa mãn mọi ràng buộc cứng và tối ưu ràng buộc mềm; "
        "kiểm tra xung đột tức thời khi kéo–thả; xếp lại cục bộ khi giảng viên báo bận; xuất lịch ra Excel, PDF, iCalendar; đồng thời tích hợp "
        "kiểm chứng hình thức bằng Lean 4 và hai phần mở rộng gồm sinh cột nhánh–giá (branch-and-price) và xếp lịch bền vững công bằng.",
    )
    add_body(
        doc,
        "Báo cáo trình bày cơ sở toán học, cách mô hình hóa, các thuật toán cốt lõi kèm chứng minh, thiết kế phần mềm, kết quả kiểm thử "
        "và thực nghiệm đầy đủ trên 21 bộ chuẩn quốc tế ITC 2007 Track 3 cùng dữ liệu quy mô cấp trường (368 lớp, 55 phòng, 42 ca). "
        "Nhóm cũng đối chiếu trung thực các tiêu chí đã đạt, phần chưa hoàn thiện và khả năng tái lập của sản phẩm.",
    )

    # ---------- MỤC LỤC ----------
    add_chapter_heading(doc, "MỤC LỤC", page_break=True, center=True)
    add_toc_field(doc)

    # ---------- CHƯƠNG 1. MỞ ĐẦU ----------
    add_chapter_heading(doc, "CHƯƠNG 1. MỞ ĐẦU", page_break=True)
    add_section_heading(doc, "1.1. Lý do chọn đề tài")
    add_body(
        doc,
        "Xếp thời khóa biểu học kỳ là công việc lặp lại mỗi học kỳ tại mọi trường đại học và phổ thông. Khi làm thủ công trên bảng tính, "
        "chỉ cần một thay đổi nhỏ về phòng học hoặc lịch bận của giảng viên cũng có thể kéo theo chuỗi xung đột phức tạp. Với quy mô hàng trăm "
        "lớp học phần, không gian cấu hình tăng theo hàm mũ — ví dụ bộ dữ liệu quy mô cấp trường 368 lớp, 55 phòng, 42 ca có tới 10^1237,81 "
        "phương án thô — nên không thể giải bằng duyệt vét cạn hay kinh nghiệm thủ công.",
    )
    add_body(
        doc,
        "Nhóm chọn đề tài TimeTabler vì bài toán gắn trực tiếp với Dự án 3.1 của giáo trình Toán rời rạc (Nguyên lý đếm, Quay lui, Tối ưu tổ hợp, "
        "Tô màu đồ thị) và tạo ra một sản phẩm web PWA hữu ích, có thể kiểm nghiệm trên bộ chuẩn quốc tế ITC 2007 Track 3.",
    )

    add_section_heading(doc, "1.2. Mục tiêu")
    for item in (
        "Nhập và tiền kiểm tra dữ liệu lớp học phần, phòng học từ Excel theo 2 định dạng (F1).",
        "Xếp lịch tự động thỏa mãn 100% ràng buộc cứng và tối ưu hàm phạt mềm bằng Backtracking MRV+FC và SA chuỗi Kempe (F2, T2, T6).",
        "Xây dựng giao diện lịch tuần hỗ trợ lọc theo giảng viên, phòng học, nhóm sinh viên; kéo–thả kiểm tra xung đột tức thời dưới 100 ms (F3, N4).",
        "Xếp lại cục bộ khi giảng viên báo bận với số lớp thay đổi ít nhất, dưới 5 giây (F4, N4).",
        "Xuất lịch đa định dạng Excel (.xlsx), PDF khổ A4 ngang và iCalendar (.ics) kèm nền tảng web cài đặt được PWA (F5, F6).",
        "Chứng minh hình thức cận trên sắc số χ(G) ≤ Δ(G) + 1 và cận dưới clique ω(G) ≤ χ(G) bằng Lean 4 không dùng sorry (M6, T3).",
        "Đối chứng với mô hình OR-Tools CP-SAT trên đủ 21 bộ ITC 2007 Track 3 và dữ liệu quy mô 368 lớp/55 phòng/42 ca (N1–N3, T5).",
        "Bổ sung hai phần mở rộng: Sinh cột nhánh–giá (branch-and-price) và xếp lịch bền vững, công bằng giữa giảng viên.",
    ):
        add_bullet(doc, item)

    add_section_heading(doc, "1.3. Đối tượng và phạm vi")
    add_body(
        doc,
        "Đối tượng sử dụng chính là cán bộ phòng đào tạo (nhập dữ liệu, xếp lịch, điều chỉnh thủ công, xuất báo cáo) và giảng viên/sinh viên "
        "(xem lịch cá nhân qua trình duyệt/PWA). Phiên bản hiện tại mô hình hóa ràng buộc sức chứa phòng là ràng buộc cứng theo đúng đề bài 12 "
        "và sử dụng hàm phạt mềm gồm 2 tiêu chí phía giảng viên (tránh dạy quá 3 ca liên tiếp và hạn chế ca cuối ngày). Báo cáo ghi nhận rõ "
        "sự khác biệt này so với hàm phạt UD2 chuẩn của ITC 2007 và không khẳng định hệ thống đã tích hợp PostgreSQL bền vững hay Web Push hoàn chỉnh.",
    )

    add_section_heading(doc, "1.4. Công việc chính của nhóm")
    add_body(
        doc,
        "Nhóm phân tích cơ sở lý thuyết, xây dựng lõi thuật toán rời rạc (core), API FastAPI (backend), giao diện React/TypeScript PWA (frontend), "
        "chứng minh Lean 4 (proofs), sửa dứt điểm lỗi CI trên GitHub Actions, triển khai cấu hình host web, và chạy thực nghiệm tái lập. "
        "Phân công cụ thể từng thành viên được điền theo đóng góp thực tế của nhóm ở trang bìa và bảng phân công nội bộ.",
    )

    # ---------- CHƯƠNG 2. CƠ SỞ TOÁN HỌC ----------
    add_chapter_heading(doc, "CHƯƠNG 2. CƠ SỞ TOÁN HỌC", page_break=True)
    add_body(
        doc,
        "Các khái niệm dưới đây dẫn chiếu trực tiếp đến bốn mục của giáo trình học phần Toán rời rạc: Mục 3.1 (Nguyên lý đếm), "
        "Mục 3.7.3 (Thuật toán quay lui), Mục 3.8 (Tối ưu tổ hợp) và Mục 4.6.2 (Tô màu đồ thị).",
    )
    add_section_heading(doc, "2.1. Nguyên lý đếm và không gian tìm kiếm (Mục 3.1)")
    add_body(
        doc,
        "Theo nguyên lý nhân, nếu một cấu hình gồm |L| lựa chọn độc lập và mỗi lớp học phần được chọn một trong |S|·|P| cặp (ca, phòng), "
        "thì kích thước không gian tìm kiếm thô là (|S|·|P|)^|L|. Để tránh tràn số nguyên khi |L| lớn, chương trình tính giá trị log₁₀:",
    )
    add_formula(doc, "log₁₀ Ω = |L| · log₁₀(|S| · |P|)")

    add_section_heading(doc, "2.2. Đồ thị xung đột, sắc số và clique (Mục 4.6.2)")
    add_body(
        doc,
        "Đồ thị xung đột G = (L, E) là đồ thị đơn vô hướng trong đó hai lớp phân biệt ℓ, ℓ' có cạnh khi cùng giảng viên hoặc có chung ít nhất "
        "một nhóm sinh viên. Một phép tô màu hợp lệ gán mỗi đỉnh một màu trong {0, ..., k−1} sao cho hai đỉnh kề nhau khác màu. "
        "Sắc số χ(G) là số màu nhỏ nhất tồn tại phép tô hợp lệ. Clique K ⊆ L là tập đỉnh đôi một kề nhau; số clique ω(G) là kích thước clique lớn nhất. "
        "Với mọi đồ thị đơn hữu hạn G có bậc lớn nhất Δ(G), ta luôn có chuỗi bất đẳng thức kẹp:",
    )
    add_formula(doc, "ω(G) ≤ χ(G) ≤ Δ(G) + 1")

    add_section_heading(doc, "2.3. Bài toán thỏa mãn ràng buộc và quay lui (Mục 3.7.3)")
    add_body(
        doc,
        "Bài toán chọn ca là bài toán thỏa mãn ràng buộc (CSP) gồm biến L, miền giá trị D_ℓ ⊆ S \\ U(ℓ) và ràng buộc khác màu trên các cạnh E. "
        "Quay lui kết hợp MRV (Minimum Remaining Values — ưu tiên biến có ít giá trị hợp lệ nhất), Degree Heuristic (hòa chọn đỉnh có bậc cao nhất) "
        "và Forward Checking (xóa ngay giá trị xung đột ở láng giềng chưa gán, phát hiện miền rỗng sớm) giúp cắt tỉa mạnh cây tìm kiếm mà vẫn bảo toàn tính đầy đủ.",
    )

    add_section_heading(doc, "2.4. Ghép cặp đồ thị hai phía và định lý Hall (Mục 3.8)")
    add_body(
        doc,
        "Khi đã cố định ca s cho tập lớp L_s, phân phòng là bài toán ghép cặp trên đồ thị hai phía B_s = (L_s ∪ P, F_s) với cạnh ℓp khi n_ℓ ≤ cap(p). "
        "Theo định lý Hall (1935), ghép cặp phủ hết L_s tồn tại khi và chỉ khi với mọi tập con A ⊆ L_s ta có |N(A)| ≥ |A|. "
        "Do các tập lân cận lồng nhau theo sức chứa, sau khi sắp giảm dần cả lớp lẫn phòng, điều kiện Hall rút gọn thành n_i ≤ cap(p_i) với mọi i.",
    )

    add_section_heading(doc, "2.5. Tính NP-đầy đủ và quy hoạch nguyên (Mục 3.8)")
    add_body(
        doc,
        "Bài toán quyết định k-COLORING là NP-đầy đủ với mọi số nguyên cố định k ≥ 3 (Karp, 1972). Khi quy dẫn đa thức từ k-tô màu sang "
        "xếp lịch không quá k ca, bài toán xếp thời khóa biểu cũng NP-đầy đủ. Mô hình quy hoạch nguyên (ILP) sử dụng biến nhị phân x_{ℓsp} ∈ {0, 1} "
        "và cho phép đối chiếu cận trên (UB) và cận dưới đối ngẫu (LB) với độ lệch tương đối gap = (UB − LB) / max(ε, |LB|).",
    )

    add_section_heading(doc, "2.6. Luyện kim mô phỏng và chuỗi Kempe (Mục 3.8)")
    add_body(
        doc,
        "Chuỗi Kempe trên hai màu (s₁, s₂) là một thành phần liên thông của đồ thị con cảm sinh G[c⁻¹({s₁, s₂})]. Hoán đổi màu s₁ ↔ s₂ trên "
        "toàn chuỗi luôn giữ nguyên tính hợp lệ của phép tô. Luyện kim mô phỏng (Simulated Annealing — SA) chấp nhận bước chuyển giảm phạt (Δ ≤ 0) "
        "và chấp nhận bước tăng phạt với xác suất exp(−Δ / T) để thoát cực trị địa phương.",
    )

    # ---------- CHƯƠNG 3. MÔ HÌNH HÓA BÀI TOÁN ----------
    add_chapter_heading(doc, "CHƯƠNG 3. MÔ HÌNH HÓA BÀI TOÁN", page_break=True)
    add_section_heading(doc, "3.1. Đầu vào và đầu ra")
    add_styled_table(
        doc,
        ["Thành phần", "Ký hiệu toán học", "Mô tả / Cấu trúc dữ liệu"],
        [
            ["Lớp học phần", "ℓ ∈ L", "Course(id, lecturer, size, groups, unavailable_slots)"],
            ["Phòng học", "p ∈ P, cap(p)", "Room(id, capacity)"],
            ["Ca học", "s ∈ S = {0..|S|−1}", "num_slots, slots_per_day (ngày = ⌊s/d⌋, ca = s mod d)"],
            ["Đồ thị xung đột", "G = (L, E)", "TimetableInstance.adj (cạnh khi trùng GV hoặc nhóm SV)"],
            ["Lịch xếp (Nghiệm)", "σ : L → S × P", "Dict[course_id, (slot, room_id)]"],
            ["Báo cáo chất lượng", "Π(σ), UB, LB, gap", "Điểm phạt mềm, vi phạm cứng, chỉ số công bằng & bền vững"],
        ],
        col_widths_cm=[4.0, 3.8, 8.4],
    )

    add_section_heading(doc, "3.2. Các ràng buộc cứng và hàm phạt mềm")
    add_body(doc, "Nghiệm σ : L → S × P phải thỏa mãn 4 ràng buộc cứng:")
    add_bullet(doc, "g(ℓ) = g(ℓ') ∨ K(ℓ) ∩ K(ℓ') ≠ ∅  ⇒  s_ℓ ≠ s_ℓ'.", bold_prefix="Không trùng GV/SV: ")
    add_bullet(doc, "∀ ℓ ≠ ℓ', σ(ℓ) ≠ σ(ℓ').", bold_prefix="Không trùng phòng–ca: ")
    add_bullet(doc, "∀ ℓ ∈ L, n_ℓ ≤ cap(p_ℓ).", bold_prefix="Sức chứa phòng: ")
    add_bullet(doc, "∀ ℓ ∈ L, s_ℓ ∉ U(ℓ).", bold_prefix="Ca khả dụng: ")
    add_body(doc, "Hàm phạt mềm trong cài đặt hiện tại tổng hợp theo từng giảng viên g:")
    add_formula(doc, "Π(σ) = Σ_g [ 2 · π_last(g, σ) + 10 · π_streak(g, σ) ]")
    add_body(
        doc,
        "trong đó π_last đếm số tiết rơi vào ca cuối ngày (trọng số 2) và π_streak đếm số tiết vượt ngưỡng 3 ca dạy liên tiếp trong ngày (trọng số 10).",
        indent=False,
    )

    add_section_heading(doc, "3.3. Luồng xử lý của chương trình")
    for idx, step in enumerate(
        (
            "Người dùng nhập dữ liệu lớp học phần và phòng học từ Excel, nạp mẫu nhanh hoặc nhập tay (F1).",
            "Hệ thống dựng đồ thị xung đột G = (L, E) và kiểm tra tiền điều kiện mâu thuẫn qua validate().",
            "Pha tìm nghiệm khả thi: chạy Quay lui MRV + bậc lớn nhất + Forward Checking kết hợp kiểm tra phòng Hall (T2, T4).",
            "Pha tối ưu: chạy Luyện kim mô phỏng chuỗi Kempe (hoặc chế độ mở rộng Bền vững & Công bằng + Sinh cột).",
            "Người dùng lọc lịch, kéo–thả điều chỉnh với kiểm tra xung đột tức thời (< 100 ms), hoặc báo bận xếp lại cục bộ (F3, F4).",
            "Xuất báo cáo Excel 3 sheet có biểu đồ, bản in PDF A4 ngang hoặc tệp iCalendar .ics (F5).",
        ),
        start=1,
    ):
        add_body(doc, f"{idx}. {step}", indent=False, space_after=3.5)

    add_section_heading(doc, "3.4. Ví dụ minh họa")
    add_body(
        doc,
        "Xét thực thể kiểm thử chuẩn trong core/tests/test_unit.py gồm 4 lớp: C1 (GV1, 40 SV, K68), C2 (GV1, 30 SV, K69), "
        "C3 (GV2, 50 SV, K68), C4 (GV3, 25 SV, K69); 2 phòng R101 (50 chỗ), R102 (35 chỗ); 6 ca học (3 ca/ngày).",
    )
    add_bullet(doc, "Không gian thô (T1): (6 × 2)⁴ = 12⁴ = 20.736 cấu hình (log₁₀ = 4,3167).")
    add_bullet(doc, "Đồ thị xung đột G là đường đi P₄: C3 — C1 — C2 — C4 (3 cạnh: C1C2 cùng GV1, C1C3 cùng K68, C2C4 cùng K69).")
    add_bullet(doc, "Đại lượng: Δ(G) = 2, ω(G) = 2, χ(G) = 2 ≤ Δ(G) + 1 = 3.")
    add_bullet(doc, "Phân ca & phòng tham lam: Ca 0 gồm C1→R101 (40≤50), C4→R102 (25≤35); Ca 1 gồm C3→R101 (50≤50), C2→R102 (30≤35).")
    add_bullet(doc, "Hàm phạt mềm: không có ca cuối ngày (ca 2, 5) và không GV nào dạy > 3 ca liên tiếp ⇒ Π(σ) = 0 (tối ưu toàn cục).")

    add_section_heading(doc, "3.5. Liên hệ với kiến thức môn học")
    add_styled_table(
        doc,
        ["Nội dung giáo trình", "Ứng dụng trong TimeTabler"],
        [
            ["3.1 Nguyên lý đếm", "Tính không gian tìm kiếm (|S|·|P|)^|L| và cận chuồng bồ câu sức chứa"],
            ["3.7.3 Thuật toán quay lui", "Backtracking kết hợp MRV, bậc lớn nhất và Forward Checking (T2)"],
            ["3.8 Tối ưu tổ hợp", "Định lý Hall phân phòng, ILP/CP-SAT, SA chuỗi Kempe, Sinh cột (T4–T6)"],
            ["4.6.2 Tô màu đồ thị", "Welsh–Powell, DSATUR, clique cận dưới và chứng minh Lean 4 (T3, M6)"],
        ],
        col_widths_cm=[5.2, 11.0],
    )

    # ---------- CHƯƠNG 4. CÁC THUẬT TOÁN CHÍNH ----------
    add_chapter_heading(doc, "CHƯƠNG 4. CÁC THUẬT TOÁN CHÍNH", page_break=True)

    add_section_heading(doc, "4.1. Tô màu tham lam Welsh–Powell và DSATUR (T3)")
    add_body(
        doc,
        "Welsh–Powell sắp xếp các đỉnh giảm dần theo bậc và gán tuần tự màu nguyên không âm nhỏ nhất chưa dùng bởi láng giềng. "
        "DSATUR (Brélaz, 1979) linh hoạt hơn: ở mỗi bước chọn đỉnh chưa tô có độ bão hòa (số màu khác nhau đã xuất hiện ở láng giềng) cao nhất; "
        "nếu hòa thì chọn đỉnh có bậc cao nhất. Cả hai thuật toán luôn dùng không quá Δ(G) + 1 màu.",
    )

    add_section_heading(doc, "4.2. Tìm clique lớn và cận sắc số (T3)")
    add_body(
        doc,
        "Hàm find_large_clique thử xuất phát từ tối đa 50 đỉnh bậc cao nhất; mỗi bước mở rộng bằng đỉnh ứng viên kề với nhiều ứng viên còn lại nhất. "
        "Clique lớn nhất tìm được cho cận dưới hợp lệ ω(G) ≤ χ(G) để chứng nhận số ca tối thiểu (trên 19/21 bộ ITC 2007, ω trùng khít DSATUR).",
    )

    add_section_heading(doc, "4.3. Phân phòng tham lam theo định lý Hall (T4)")
    add_body(
        doc,
        "Với tập lớp L_s cùng học trong ca s, ta sắp lớp giảm dần theo sĩ số và phòng giảm dần theo sức chứa rồi ghép 1–1. "
        "Chứng minh: nếu tồn tại ghép cặp hợp lệ, với mỗi i xét tiền tố A_i = {1..i}; do thứ tự giảm dần, N(A_i) = {p : cap(p) ≥ n_i}. "
        "Điều kiện Hall buộc |N(A_i)| ≥ i, tương đương cap(p_i) ≥ n_i. Ngược lại nếu n_i ≤ cap(p_i) với mọi i thì phép ghép tham lam hiển nhiên hợp lệ.",
    )

    add_section_heading(doc, "4.4. Quay lui với MRV, bậc lớn nhất và kiểm tra tiến (T2)")
    add_body(
        doc,
        "Thuật toán chọn biến chưa gán có cặp (|D[x]|, −deg_G(x)) nhỏ nhất. Khi thử gán u ← s, thuật toán kiểm tra điều kiện phòng bằng Hall "
        "và xóa s khỏi miền của các láng giềng chưa gán; nếu bất kỳ láng giềng nào rỗng miền thì cắt nhánh ngay. "
        "Tính đầy đủ được bảo đảm vì: (i) Forward Checking chỉ loại giá trị xung đột trực tiếp với gán hiện tại; (ii) kiểm tra phòng Hall là điều kiện "
        "cần và đủ (mục 4.3); (iii) mọi giá trị bị xóa đều được khôi phục khi quay lui.",
    )

    add_section_heading(doc, "4.5. Luyện kim mô phỏng chuỗi Kempe và xếp lại cục bộ (T6, F4)")
    add_body(
        doc,
        "Mỗi vòng SA chọn ngẫu nhiên lớp u ở ca s₁ và ca đích s₂ ≠ s₁, tìm thành phần liên thông (chuỗi Kempe) trên G[slots ∈ {s₁, s₂}], "
        "kiểm tra tính khả dụng U(x) và khả năng xếp phòng ở cả hai ca. Nếu hợp lệ, đánh giá gia tăng ΔΠ chỉ tính lại cho các giảng viên có lớp "
        "trong chuỗi (không tính lại toàn lịch) rồi chấp nhận theo tiêu chuẩn Metropolis. Đối với F4 (local_reschedule), phiên bản cải tiến ưu tiên "
        "gán vào phòng trống nhỏ nhất đủ sức chứa ở ca đích để chỉ đổi đúng 1 lớp mà không làm xáo trộn phòng của các lớp khác.",
    )

    add_section_heading(doc, "4.6. Sinh cột nhánh–giá và xếp lịch bền vững công bằng (Mở rộng)")
    add_body(
        doc,
        "Hai phần mở rộng theo đúng định hướng đề bài đã được cài đặt tại core/timetabler_core/extensions.py:",
    )
    add_bullet(
        doc,
        "Bài toán Master thu gọn (RMP) giải trên OR-Tools GLOP với biến λ_j ≥ 0 đại diện cho từng mẫu ca khả thi I_j (tập độc lập trên G thỏa Hall) "
        "và phủ hết L: min Σ λ_j s.t. Σ_{j: ℓ ∈ I_j} λ_j ≥ 1. Bài toán con Pricing tìm mẫu ca cực đại hóa Σ π_ℓ bằng tham lam đa điểm và nhánh–cận. "
        "Kết hợp phân nhánh Ryan–Foster (branch_and_price_slots) và hàm sinh cột lịch theo giảng viên (lecturer_schedule_columns). "
        "Nguyên tắc chặt chẽ toán học: giá trị RMP chỉ được công nhận là cận dưới LP hợp lệ khi pricing hội tụ chính xác; cận sức chứa chuồng bồ câu luôn là cận dưới đúng 100%.",
        bold_prefix="Sinh cột & Nhánh–giá (Branch-and-Price): ",
    )
    add_bullet(
        doc,
        "Định nghĩa kỳ vọng số thay đổi khi giảng viên vắng đột xuất theo xác suất p_{g,s}: E[Δ(σ)] = Σ p_{g(ℓ),s_ℓ} · d(ℓ) với d(ℓ) = 1 (có phòng trống 1-bước), "
        "2 (cần đổi phòng), 6 (lớp mong manh). Đo công bằng giữa giảng viên bằng max_g Π_g và chỉ số Jain trên u_g = 1/(1+Π_g). "
        "Hàm simulated_annealing_robust_fair tối ưu hàm mục tiêu tổng hợp Φ(σ) = w_soft·ΣΠ_g + w_fair·max_g Π_g + w_robust·E[Δ].",
        bold_prefix="Xếp lịch bền vững & Công bằng: ",
    )

    add_section_heading(doc, "4.7. Độ phức tạp và tính NP-đầy đủ (M3, M7)")
    add_body(
        doc,
        "Chứng minh NP-đầy đủ (T4): với mỗi k ≥ 3 cố định, quy dẫn đa thức từ k-COLORING trên đồ thị G=(V,E) bằng cách tạo |V| lớp học phần "
        "(mỗi lớp sĩ số 1, giảng viên riêng), mỗi cạnh e=uv là một nhóm sinh viên chung K_e, và |V| phòng sức chứa 1 với |S|=k ca. "
        "Lịch hợp lệ tồn tại khi và chỉ khi G tô màu được bằng k màu.",
    )
    add_styled_table(
        doc,
        ["Thuật toán", "Độ phức tạp thời gian", "Tính chất"],
        [
            ["assign_rooms_for_slot", "O(|L_s| log |L_s|)", "Chính xác tối ưu (Hall)"],
            ["welsh_powell_coloring", "O(|V| log |V| + |E|)", "Heuristic, ≤ Δ(G) + 1 màu"],
            ["dsatur_coloring", "O(|V|² + |E|)", "Heuristic, ≤ Δ(G) + 1 màu"],
            ["solve_backtracking", "O(|S|^|L|) xấu nhất", "Đầy đủ (tìm nghiệm nếu có)"],
            ["simulated_annealing_kempe", "O(N_iter · (|E_C| + |L_s|log|L_s|))", "Metaheuristic, 0 vi phạm cứng"],
            ["check_move_conflict", "O(|L|)", "Chính xác 100%, < 1 ms"],
            ["local_reschedule (F4)", "O(|A|·|S|·(Δ + |L_s|log|L_s|))", "Ưu tiên giữ phòng cũ"],
        ],
        col_widths_cm=[5.2, 5.8, 5.2],
    )

    add_section_heading(doc, "4.8. Kiểm chứng bằng Lean 4 (M6)")
    add_body(
        doc,
        "Tệp proofs/TimeTabler/ChromaticBound.lean (biên dịch trên Lean v4.12.0 + Mathlib4 v4.12.0 qua proofs/TimeTabler.lean) "
        "chứng minh đầy đủ 3 định lý với 0 lỗi, 0 cảnh báo và 0 sorry:",
    )
    add_bullet(doc, "Chứng minh bằng quy nạp Finset.induction_on: với mọi tập đỉnh s, tồn tại phép tô f : V → Fin (G.maxDegree + 1) hợp lệ trên s.", bold_prefix="exists_partial_coloring: ")
    add_bullet(doc, "Áp dụng với s = univ để suy ra G.Colorable (G.maxDegree + 1) (cận trên χ(G) ≤ Δ(G) + 1).", bold_prefix="chromatic_le_maxDegree_add_one: ")
    add_bullet(doc, "Mọi clique s thỏa s.card ≤ n với mọi phép tô G.Colorable n (cận dưới ω(G) ≤ χ(G)).", bold_prefix="clique_card_le_of_colorable: ")
    add_body(
        doc,
        "Khó khăn thực tế đã xử lý: bản mã nguồn gốc gọi bổ đề SimpleGraph.Colorable.of_maxDegree_add_one không tồn tại trong Mathlib v4.12.0 "
        "và thiếu tệp gốc TimeTabler.lean khiến lake build lỗi trên CI. Nhóm đã viết lại chứng minh quy nạp trực tiếp bằng Finset.card_sdiff + omega "
        "và bổ sung lake-manifest.json để tái lập chính xác môi trường.",
    )

    # ---------- CHƯƠNG 5. THIẾT KẾ VÀ XÂY DỰNG PHẦN MỀM ----------
    add_chapter_heading(doc, "CHƯƠNG 5. THIẾT KẾ VÀ XÂY DỰNG PHẦN MỀM", page_break=True)
    add_section_heading(doc, "5.1. Công nghệ sử dụng")
    add_styled_table(
        doc,
        ["Công nghệ", "Vai trò"],
        [
            ["Python 3.11+ & OR-Tools 9.15", "Lõi thuật toán rời rạc, CP-SAT đối chứng và GLOP cho sinh cột"],
            ["FastAPI & Pydantic", "API REST hiệu năng cao, kiểm tra schema và serverless trên Vercel"],
            ["React 18 + TypeScript + Vite PWA", "Giao diện web cài đặt được (PWA), lưới lịch kéo–thả, lọc đa chế độ"],
            ["OpenPyXL & iCalendar", "Nhập/xuất Excel 3 sheet có biểu đồ và tệp .ics chuẩn RFC 5545"],
            ["Lean 4 + Mathlib4", "Kiểm chứng hình thức các định lý cận sắc số (0 sorry)"],
            ["pytest, Hypothesis, mypy, GitHub Actions", "Kiểm thử unit/property, branch coverage ≥ 85%, kiểm tra kiểu tĩnh & CI"],
        ],
        col_widths_cm=[6.2, 10.0],
    )

    add_section_heading(doc, "5.2. Các phần chính")
    for part in (
        "core/timetabler_core/: models, room_assignment, coloring, backtracking, local_search, reschedule, io_itc2007, cpsat_reference, extensions.",
        "backend/app/: main.py, schemas.py, routers/schedule.py (9 endpoint REST gồm /solve, /solve-robust, /bounds, /check-conflict, /reschedule, /import/excel, /template/excel, /export/excel, /export/ical), routers/notifications.py và services/ical_export.py.",
        "frontend/src/: App.tsx (thanh công cụ F1–F5, nạp mẫu 18 lớp, thẻ chỉ số mở rộng), components/ScheduleGrid.tsx (lưới tuần kéo–thả, bộ lọc), api/client.ts (gọi API stateless + xuất PDF A4 ngang).",
        "api/index.py, vercel.json, requirements.txt: cấu hình triển khai full-stack Frontend PWA + FastAPI Serverless trên Vercel.",
        "proofs/: mã nguồn Lean 4 cùng lakefile.lean, lean-toolchain và lake-manifest.json.",
    ):
        add_bullet(doc, part)

    add_section_heading(doc, "5.3. Giao diện")
    add_body(
        doc,
        "Dưới đây là ảnh chụp màn hình thật từ ứng dụng web TimeTabler đang chạy (kèm video demo Demo_TimeTabler.mp4 minh họa trọn vẹn 6 bước thao tác):",
    )
    add_figure(doc, FIGS / "ui_1_data_f1.png", "Hình 5.1 – Giao diện quản lý và nhập dữ liệu lớp học phần, phòng học (F1)", width_cm=15.0)
    add_figure(doc, FIGS / "ui_2_solved_f2.png", "Hình 5.2 – Kết quả xếp lịch tự động trên lưới tuần (F2)", width_cm=15.0)
    add_figure(doc, FIGS / "ui_3_extensions.png", "Hình 5.3 – Chế độ mở rộng: Bền vững, Công bằng (Jain) & Cận LP Sinh cột", width_cm=15.0)
    add_figure(doc, FIGS / "ui_4_filter_conflict_f3.png", "Hình 5.4 – Kéo–thả phát hiện xung đột giảng viên/phòng tức thời (F3/N4)", width_cm=15.0)
    add_figure(doc, FIGS / "ui_5_reschedule_f4.png", "Hình 5.5 – Báo bận giảng viên và xếp lại cục bộ ưu tiên giữ phòng (F4)", width_cm=15.0)

    add_section_heading(doc, "5.4. Cách chạy chương trình và triển khai Web")
    add_body(doc, "Chạy cục bộ Backend (cổng 8000) và Frontend (cổng 5173):", indent=False)
    add_code_block(
        doc,
        "cd backend && uv sync && uv run uvicorn app.main:app --reload --port 8000\n"
        "cd frontend && npm install && npm run dev\n"
        "# Hoặc triển khai bằng Docker Compose:\n"
        "docker compose up --build -d\n"
        "# Hoặc triển khai Vercel Serverless (tên miền timetable*):\n"
        "npx vercel --prod --name timetable",
    )

    add_section_heading(doc, "5.5. Lưu trữ và xuất nhập dữ liệu")
    add_body(
        doc,
        "Các endpoint /check-conflict và /reschedule hỗ trợ chế độ không trạng thái (stateless) bằng cách nhận kèm danh sách courses/rooms từ client, "
        "giúp ứng dụng vận hành ổn định trên môi trường serverless (Vercel) mà không phụ thuộc cache RAM của một phiên máy chủ cố định. "
        "Xuất Excel tạo tệp 3 sheet (Lich_Tuan, Danh_Sach_Lop, Thong_Ke) kèm 2 biểu đồ cột phân bổ theo Thứ và Ca; xuất PDF dùng HTML in A4 ngang giữ màu nền; "
        "xuất iCalendar tạo tệp .ics chuẩn RFC 5545.",
    )

    # ---------- CHƯƠNG 6. KIỂM THỬ VÀ KẾT QUẢ ----------
    add_chapter_heading(doc, "CHƯƠNG 6. KIỂM THỬ VÀ KẾT QUẢ", page_break=True)
    add_section_heading(doc, "6.1. Mục đích")
    add_body(
        doc,
        "Kiểm thử nhằm xác minh tính đúng của mô hình, ràng buộc cứng, các định lý toán học (Hall, cận màu, chuỗi Kempe, sinh cột), "
        "kiểu dữ liệu tĩnh, chứng minh Lean 4, và đánh giá hiệu năng thực tế trên cả 21 bộ chuẩn quốc tế ITC 2007 lẫn dữ liệu quy mô cấp trường.",
    )

    add_section_heading(doc, "6.2. Các kiểm thử đã ghi nhận")
    add_styled_table(
        doc,
        ["Nội dung kiểm thử", "Quy mô / Kết quả", "Mục đích"],
        [
            ["Unit tests (core)", "17 bài kiểm thử (17 đạt)", "validate, BT, SA, parser .ctt, CP-SAT, F4, extensions"],
            ["Property-based (Hypothesis)", "Hall greedy & DSATUR ≤ Δ+1", "Kiểm chứng thuộc tính toán học trên dữ liệu ngẫu nhiên"],
            ["Branch coverage (pytest-cov)", "87,95% (vượt ngưỡng 85%)", "Đo độ bao phủ nhánh sau khi thêm mô-đun mở rộng"],
            ["Kiểm tra kiểu tĩnh (mypy strict)", "0 lỗi trên 10 tệp nguồn", "Bảo đảm an toàn kiểu toàn bộ lõi thuật toán"],
            ["Lean 4 (ChromaticBound.lean)", "Build thành công, 0 sorry", "Kiểm chứng hình thức χ ≤ Δ+1 và ω ≤ χ"],
            ["Frontend PWA (tsc + Vite)", "Build thành công (865 ms)", "Kiểm tra TypeScript và sinh Service Worker PWA"],
        ],
        col_widths_cm=[5.2, 4.8, 6.2],
    )

    add_section_heading(doc, "6.3. Ví dụ kiểm tra bằng tay")
    add_body(
        doc,
        "Với ví dụ 4 lớp ở Mục 3.4 (12⁴ = 20.736 cấu hình), kết quả chạy solve_backtracking, dsatur_coloring và simulated_annealing_kempe "
        "trùng khớp hoàn toàn với tính tay: 2 màu (ω = χ = 2 ≤ 3), xếp vào 2 phòng hợp lệ và phạt mềm bằng 0.",
    )

    add_section_heading(doc, "6.4. Thực nghiệm trên 21 bộ chuẩn ITC 2007 và đối chiếu CP-SAT")
    add_body(
        doc,
        "Cấu hình máy đo: CPU 12th Gen Intel Core i5-12500H (12 nhân, 16 luồng), RAM 15,6 GB, Windows 11, Python 3.12.10, OR-Tools 9.15.6755. "
        "Giới hạn Backtracking: 60s/bộ; SA: 20.000 vòng (seed 42); CP-SAT: 60s/bộ.",
    )

    itc_table_rows = []
    for r in itc_rows:
        bt_txt = f"{float(r['bt_time_s']):.3f}" if r["bt_feasible"] == "1" else "Fail"
        sa_txt = f"{r['sa_penalty_init']}→{r['sa_penalty']}" if r["bt_feasible"] == "1" else "–"
        ub_txt = "∞" if r["cpsat_UB"] == "inf" else f"{float(r['cpsat_UB']):.0f}"
        lb_txt = f"{float(r['cpsat_LB']):.0f}"
        if r["cpsat_status"] == "OPTIMAL":
            gap_txt = "0%"
        elif r["cpsat_UB"] == "inf":
            gap_txt = "–"
        elif float(r["cpsat_LB"]) == 0.0:
            gap_txt = "N/A"
        else:
            gap_txt = f"{float(r['cpsat_gap'])*100:.1f}%"
        itc_table_rows.append([
            r["instance"], r["n_lectures"], r["n_rooms"], r["n_slots"],
            r["clique_lb"], r["dsatur_colors"], r["wp_colors"],
            bt_txt, sa_txt, r["cpsat_status"][:4], f"{ub_txt}/{lb_txt}", gap_txt,
        ])

    add_styled_table(
        doc,
        ["Bộ", "|L|", "|P|", "|S|", "ω", "DS", "WP", "BT(s)", "SA init→sau", "CP", "UB/LB", "Gap"],
        itc_table_rows,
        col_widths_cm=[1.7, 1.0, 0.9, 0.9, 0.85, 0.85, 0.85, 1.35, 2.35, 1.25, 1.65, 1.2],
        font_size=8.6,
        align_cols=["l", "r", "r", "r", "r", "r", "r", "r", "c", "c", "c", "r"],
    )

    add_figure(doc, FIGS / "fig1_coloring_bounds.png", "Hình 6.1 – Cận dưới clique ω(G), DSATUR và Welsh–Powell trên 21 bộ ITC 2007 Track 3", width_cm=15.4)
    add_figure(doc, FIGS / "fig2_sa_penalty.png", "Hình 6.2 – So sánh hàm phạt mềm trước và sau SA chuỗi Kempe (16 bộ khả thi)", width_cm=15.4)
    add_figure(doc, FIGS / "fig3_cpsat_ub_lb.png", "Hình 6.3 – Đối chứng cận trên UB và cận dưới LB của OR-Tools CP-SAT (60s/bộ)", width_cm=15.4)

    add_section_heading(doc, "6.5. Thực nghiệm quy mô cấp trường (368 lớp), F4/N4 và phần mở rộng")
    add_styled_table(
        doc,
        ["Chỉ tiêu thực nghiệm", "Kết quả đo thực tế", "Ngưỡng đề bài / Đánh giá"],
        [
            ["Quy mô bộ tổng hợp (seed 2026)", "368 lớp, 55 phòng, 42 ca, 116 GV, 60 nhóm SV, 2.408 cạnh", "≥ 300 lớp, 50 P, 30 ca (Đạt)"],
            ["log₁₀ không gian tìm kiếm (T1)", f"{synth['instance']['log10_search_space']}", "Đã tính chính xác"],
            ["Cận sắc số (T3)", f"ω = WP = DSATUR = {synth['instance']['clique_lb']} (Δ+1 = {synth['instance']['delta_plus_1']})", "Chứng nhận χ = 14"],
            ["Backtracking nghiệm đầu (N3)", f"{synth['backtracking']['time_s']} s, 0 vi phạm, phạt đầu {synth['backtracking']['init_soft_penalty']}", "< 60 s (Đạt)"],
            ["SA Kempe (3 seed, 20.000 vòng)", f"Phạt {synth['simulated_annealing']['penalty_mean']} ± 0,0 trong {synth['simulated_annealing']['time_mean_s']} s", "0 vi phạm cứng (Đạt)"],
            ["CP-SAT đối chứng (60s)", f"OPTIMAL, UB=LB=0, giải {synth['cpsat']['solver_wall_time_s']} s", "SA nhanh gấp ~79×"],
            ["Xếp lại cục bộ F4 (20 sự kiện)", f"20/20 (100%), TB {synth['reschedule_f4']['time_mean_ms']} ms, max {synth['reschedule_f4']['time_max_ms']} ms", "< 5 s (Đạt)"],
            ["Kiểm tra xung đột N4 (1.000 lần)", f"TB {synth['conflict_check_n4']['time_mean_ms']} ms, max {synth['conflict_check_n4']['time_max_ms']} ms", "< 100 ms (Đạt)"],
        ],
        col_widths_cm=[5.6, 6.2, 4.4],
        font_size=10.2,
    )

    if ext.get("bounds"):
        b_rows = [
            [
                b["instance"],
                f"{b['lp_assign_bound']:.1f}",
                str(b["clique_bound"]),
                str(b["capacity_lb"]),
                f"{b['cg_lp_bound']:.1f}",
                str(b["num_columns"]),
                "Vô nghiệm" if b["certifies_infeasible"] else "Chưa loại",
            ]
            for b in ext["bounds"]
        ]
        add_body(doc, "Kết quả so sánh cận dưới Mở rộng 1 (LP dạng gán chuẩn, clique ω, cận sức chứa và sinh cột):", indent=False)
        add_styled_table(
            doc,
            ["Bộ dữ liệu", "LP gán", "Clique ω", "Cap LB", "LB mở rộng", "Số cột", "Kết luận"],
            b_rows,
            col_widths_cm=[3.0, 1.8, 1.9, 1.8, 2.3, 1.8, 3.6],
            font_size=9.8,
            align_cols=["l", "r", "r", "r", "r", "r", "c"],
        )

    if ext.get("robust_fair"):
        rf_rows = []
        for r in ext["robust_fair"]:
            sa = r["sa_standard"]
            rf = r["sa_robust_fair"]
            fi = r["f4_improved"]
            rf_rows.append([
                r["instance"],
                f"{sa['total_soft_penalty']} / {sa['max_lecturer_penalty']}",
                f"{rf['total_soft_penalty']} / {rf['max_lecturer_penalty']}",
                f"{sa['expected_disruption']:.2f} → {rf['expected_disruption']:.2f}",
                f"{sa['jain_fairness']:.3f} → {rf['jain_fairness']:.3f}",
                f"{fi['changed_mean']} lớp",
            ])
        add_body(doc, "Kết quả Mở rộng 2 (SA chuẩn so với SA Bền vững & Công bằng, kèm số lớp đổi TB của F4 sau cải tiến giữ phòng):", indent=False)
        add_styled_table(
            doc,
            ["Bộ dữ liệu", "SA (Tổng/Max)", "RF (Tổng/Max)", "E[Δ] SA→RF", "Jain SA→RF", "F4 đổi TB"],
            rf_rows,
            col_widths_cm=[2.6, 2.7, 2.7, 3.1, 3.0, 2.1],
            font_size=9.5,
            align_cols=["l", "c", "c", "c", "c", "c"],
        )

    add_section_heading(doc, "6.6. Kết quả và giới hạn")
    add_body(
        doc,
        f"Trên 21 bộ ITC 2007 Track 3: ω(G) trùng khít DSATUR ở {n_exact_chi}/21 bộ; Backtracking giải {n_bt_ok}/21 bộ với 0 vi phạm cứng; "
        f"CP-SAT giải {n_cp_ok}/21 bộ ({n_cp_opt} OPTIMAL gap 0%). Riêng comp01 được xác nhận vô nghiệm toán học (64 tiết > 60 chỗ phòng lớn) "
        "do ràng buộc sức chứa được giữ cứng. Lưu ý trung thực: CP-SAT chạy giới hạn 60s/bộ (không phải 10 phút như N2); hàm phạt mềm khác UD2 chuẩn "
        "nên không so trực tiếp với kết quả tốt nhất đã công bố (BKS) của ITC 2007; dữ liệu VJU thật không có trong kho mã nên N3 dùng dữ liệu tổng hợp cùng quy mô.",
    )

    # ---------- CHƯƠNG 7. THẢO LUẬN VÀ HẠN CHẾ ----------
    add_chapter_heading(doc, "CHƯƠNG 7. THẢO LUẬN VÀ HẠN CHẾ", page_break=True)
    add_section_heading(doc, "7.1. Kết quả đạt được")
    for item in (
        "Xây dựng trọn vẹn ứng dụng web PWA TimeTabler gồm lõi Python, API FastAPI, giao diện React/TypeScript và cấu hình triển khai Vercel serverless.",
        "Chứng minh chặt chẽ các định lý T1–T6 và kiểm chứng hình thức thành công bằng Lean 4 (0 sorry).",
        "Bổ sung 2 phần mở rộng thực thụ (Branch-and-Price sinh cột, Xếp lịch bền vững & công bằng giữa GV) và cải tiến F4 ưu tiên giữ phòng.",
        "Đạt 4/4 job GitHub Actions CI xanh với branch coverage 87,95% (vượt ngưỡng 85%) và mypy --strict 0 lỗi.",
        "Thực nghiệm trung thực, minh bạch trên đủ 21 bộ ITC 2007 Track 3 và quy mô cấp trường 368 lớp/55 phòng/42 ca.",
    ):
        add_bullet(doc, item)

    add_section_heading(doc, "7.2. Hạn chế")
    for item in (
        "Chưa tích hợp cơ sở dữ liệu PostgreSQL/Redis cho lưu trữ dài hạn và đa người dùng đồng thời.",
        "Web Push phía server (F6) mới dừng ở endpoint đăng ký subscription, chưa triển khai khóa VAPID gửi thông báo nền.",
        "Chưa cài đặt hàm phạt UD2 chuẩn của ITC 2007 và chế độ nới lỏng sức chứa phòng có phạt mềm.",
        "Với đồ thị lớn (> 120 tiết), bài toán con Pricing của sinh cột hiện dùng tham lam có giới hạn thời gian nên chỉ được dùng để sinh cột heuristic; cận dưới chắc chắn dựa vào clique và chuồng bồ câu sức chứa.",
        "Chưa thực hiện kiểm thử đột biến (mutation testing) và chưa có dữ liệu vận hành thật đã ẩn danh của VJU để so với lịch xếp tay.",
    ):
        add_bullet(doc, item)

    add_section_heading(doc, "7.3. Bài học rút ra")
    add_body(
        doc,
        "Quá trình làm đề tài cho thấy khoảng cách đáng kể giữa lý thuyết và kỹ thuật phần mềm thực tế: chỉ một thay đổi API nhỏ (OR-Tools 9.15 "
        "bỏ tên hàm CamelCase) hay một bổ đề không tồn tại trong phiên bản Mathlib v4.12 cũng làm gãy toàn bộ pipeline CI. "
        "Đồng thời, việc kiểm tra tính chặt chẽ toán học (ví dụ không bao giờ coi giá trị RMP chưa hội tụ là cận dưới hợp lệ) quan trọng không kém tốc độ chạy thuật toán.",
    )

    # ---------- CHƯƠNG 8. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN ----------
    add_chapter_heading(doc, "CHƯƠNG 8. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", page_break=True)
    add_section_heading(doc, "8.1. Kết luận")
    add_body(
        doc,
        "Nhóm đã hoàn thành đầy đủ đề tài TimeTabler từ cơ sở lý thuyết, mô hình toán học, lõi thuật toán T1–T6, kiểm chứng hình thức Lean 4, "
        "hai hướng mở rộng (sinh cột nhánh–giá và xếp lịch bền vững công bằng), đến ứng dụng web PWA và thực nghiệm trên 21 bộ chuẩn ITC 2007 "
        "cùng dữ liệu quy mô 368 lớp/55 phòng/42 ca. Sản phẩm đạt chất lượng kỹ thuật cao với 4/4 job CI xanh, đáp ứng vượt ngưỡng thời gian N3 và N4.",
    )

    add_section_heading(doc, "8.2. Hướng phát triển")
    for item in (
        "Tích hợp PostgreSQL/Redis và xác thực phân quyền cho cán bộ đào tạo, giảng viên và sinh viên.",
        "Hoàn thiện Web Push VAPID gửi thông báo thời gian thực tới đúng người bị ảnh hưởng bởi F4.",
        "Bổ sung chế độ đánh giá hàm phạt UD2 chuẩn ITC 2007 để so sánh trực tiếp với BKS quốc tế.",
        "Tối ưu bài toán con Pricing (giải bằng ILP/ZDD) để sinh cột hội tụ chính xác trên đồ thị > 300 tiết.",
        "Áp dụng thử nghiệm trên dữ liệu thực tế đã ẩn danh của Trường Đại học Việt Nhật.",
    ):
        add_bullet(doc, item)

    add_section_heading(doc, "8.3. Lời kết")
    add_body(
        doc,
        "Nhóm xin chân thành cảm ơn TS. Phạm Văn Khánh đã tận tình giảng dạy và hướng dẫn trong suốt học phần Toán rời rạc. "
        "Nhóm rất mong nhận được góp ý của thầy để tiếp tục hoàn thiện hệ thống TimeTabler.",
    )

    # ---------- CHƯƠNG 9. ĐỐI CHIẾU YÊU CẦU, ĐỘ TIN CẬY VÀ KHẢ NĂNG TÁI LẬP ----------
    add_chapter_heading(doc, "CHƯƠNG 9. ĐỐI CHIẾU YÊU CẦU, ĐỘ TIN CẬY VÀ KHẢ NĂNG TÁI LẬP", page_break=True)
    add_section_heading(doc, "9.1. Kiểm thử theo tính chất và độ bao phủ nhánh")
    add_body(
        doc,
        "Ngoài 17 bài unit test phủ các mô-đun cốt lõi và phần mở rộng, bộ test_properties.py sử dụng Hypothesis sinh dữ liệu ngẫu nhiên để kiểm chứng "
        "hai tính chất tổng quát: (1) thuật toán phân phòng tham lam trả về ghép cặp hợp lệ khi và chỉ khi điều kiện Hall thỏa mãn; (2) mọi phép tô DSATUR "
        "đều hợp lệ và dùng ≤ Δ(G) + 1 màu. Độ bao phủ nhánh tổng thể đạt 87,95% (vượt ngưỡng 85%), mypy --strict đạt 0 lỗi trên cả 10 tệp nguồn.",
    )

    add_section_heading(doc, "9.2. Kiểm thử đột biến và giới hạn còn thiếu")
    add_body(
        doc,
        "Mặc dù gói mutmut đã được khai báo trong core/pyproject.toml, nhóm chưa có báo cáo mutation score được xác nhận cho toàn bộ lõi "
        "tại thời điểm nộp báo cáo (môi trường Windows không chạy ổn định mutmut fork). Do đó hạng mục kiểm thử đột biến được đánh dấu hoàn thành một phần.",
    )

    add_section_heading(doc, "9.3. Đo hiệu năng và giới hạn kết luận")
    add_body(
        doc,
        "Báo cáo đã ghi nhận đầy đủ cấu hình phần cứng/phần mềm, thời gian chạy đơn lẻ trên 21 bộ ITC 2007, trung bình/độ lệch chuẩn qua 3 seed "
        "cho SA trên bộ 368 lớp, trung bình/cực đại cho 20 sự kiện F4 và 1.000 lượt kiểm tra xung đột N4. Tuy nhiên chưa có hồ sơ profiler chi tiết "
        "(median/IQR qua ≥ 30 lần chạy có warm-up), nên đánh giá hiệu năng sâu (R8) được ghi nhận hoàn thành phần lớn nhưng chưa đầy đủ mọi thống kê phân vị.",
    )

    add_section_heading(doc, "9.4. Tái lập kết quả và chạy từ mã nguồn")
    add_body(
        doc,
        "Dự án cố định phiên bản phụ thuộc bằng core/uv.lock, backend/uv.lock, frontend/package-lock.json và proofs/lake-manifest.json. "
        "Toàn bộ script thực nghiệm (benchmark_itc2007.py, experiment_synthetic.py, experiment_extensions.py, plot_results.py) đều dùng seed cố định "
        "và xuất tệp kết quả JSON/CSV trong thư mục results/ của repository để người chấm có thể tái lập trực tiếp.",
    )

    add_section_heading(doc, "9.5. Tích hợp liên tục và quy trình Git")
    add_body(
        doc,
        "Kho mã GitHub (https://github.com/Siro0217/TimeTabler) đã cấu hình workflow GitHub Actions gồm 4 job chạy song song: "
        "(1) Core Algorithms (pytest + coverage ≥ 85% + mypy), (2) Formal Verification (Lean 4 - no sorry), "
        "(3) Backend API (FastAPI check) và (4) Frontend PWA (TypeScript + Vite build). Cả 4 job đã xác nhận xanh (success) trên GitHub.",
    )

    add_section_heading(doc, "9.6. Phạm vi chứng minh hình thức")
    add_body(
        doc,
        "Kiểm chứng Lean 4 bao phủ định lý cận trên sắc số χ(G) ≤ Δ(G) + 1 và cận dưới clique ω(G) ≤ χ(G) trên đồ thị đơn hữu hạn. "
        "Chứng minh không phụ thuộc tiên đề bổ sung và không có sorry. Các phần còn lại (tính đúng của toàn bộ mã Python/TypeScript, CP-SAT, SA, giao diện) "
        "được kiểm chứng bằng kiểm thử tự động chứ chưa hình thức hóa trong Lean 4.",
    )

    add_section_heading(doc, "9.7. Khai báo sử dụng công cụ AI")
    add_body(
        doc,
        "Nhóm có sử dụng trợ lý AI (Antigravity) hỗ trợ chẩn đoán và sửa lỗi CI (API OR-Tools 9.15, chứng minh quy nạp Lean 4 không dùng sorry), "
        "triển khai mã phần mở rộng, viết script thực nghiệm/biểu đồ/video demo, và hỗ trợ biên soạn bản thảo thuyết trình và báo cáo. "
        "Toàn bộ mã nguồn, chứng minh Lean 4, kết quả CI và số liệu thực nghiệm đều đã được chạy và kiểm chứng trực tiếp bằng công cụ tự động. "
        "Nhóm chịu trách nhiệm cuối cùng về nội dung nộp.",
    )

    add_section_heading(doc, "9.8. Bảng tự đánh giá mức độ đáp ứng")
    for code, desc in (
        ("R1 – Thuật toán lõi tự cài đặt: ", "Đạt. Đã tự cài đặt Backtracking MRV+FC, Welsh–Powell, DSATUR, clique, Hall greedy, SA Kempe, F4, Column Generation & Robust/Fair; OR-Tools chỉ dùng làm đối chứng (CP-SAT) và bộ giải LP (GLOP)."),
        ("R3 – Kiểm thử: ", "Đạt một phần (tốt). Có 17 unit test, property-based Hypothesis, branch coverage 87,95% (> 85%), mypy strict 0 lỗi; chưa có mutation score trên Windows."),
        ("R4 – Tái lập: ", "Đạt. Có uv.lock, package-lock.json, lake-manifest.json, seed cố định, CSV/JSON kết quả và hướng dẫn chi tiết."),
        ("R5 – Dữ liệu và giấy phép: ", "Đạt. Dùng bộ chuẩn công khai ITC 2007 Track 3 và dữ liệu tổng hợp (không chứa dữ liệu cá nhân)."),
        ("R6 – Giao diện: ", "Đạt. Giao diện React PWA đầy đủ F1–F5 và nút mở rộng; đã quay video demo và chụp ảnh thực tế bằng Playwright + Edge."),
        ("R7 – Khả năng chạy: ", "Đạt. Chạy cục bộ mượt (uv/npm/Docker Compose) và đã cấu hình sẵn Vercel full-stack (api/index.py, vercel.json, requirements.txt)."),
        ("R8 – Hiệu năng: ", "Đạt phần lớn. Có đối chứng UB/LB/gap với CP-SAT và đo F4/N4; chưa có profiler và median/IQR ≥ 30 lần chạy."),
        ("R9 – CI và review: ", "Đạt. 4/4 job GitHub Actions CI chạy xanh trên nhánh main."),
    ):
        add_bullet(doc, desc, bold_prefix=code)

    # ---------- PHỤ LỤC A ----------
    add_chapter_heading(doc, "PHỤ LỤC A. TÀI LIỆU THAM KHẢO", page_break=True)
    refs = [
        "[1] D. J. A. Welsh and M. B. Powell, \"An upper bound for the chromatic number of a graph and its application to timetabling problems,\" The Computer Journal, vol. 10, no. 1, pp. 85–86, 1967.",
        "[2] D. Brélaz, \"New methods to color the vertices of a graph,\" Communications of the ACM, vol. 22, no. 4, pp. 251–256, 1979.",
        "[3] P. Hall, \"On representatives of subsets,\" Journal of the London Mathematical Society, vol. 10, no. 1, pp. 26–30, 1935.",
        "[4] M. R. Garey and D. S. Johnson, Computers and Intractability: A Guide to the Theory of NP-Completeness. W. H. Freeman, 1979.",
        "[5] R. M. Karp, \"Reducibility among combinatorial problems,\" in Complexity of Computer Computations, Plenum, 1972, pp. 85–103.",
        "[6] S. Kirkpatrick, C. D. Gelatt, and M. P. Vecchi, \"Optimization by simulated annealing,\" Science, vol. 220, no. 4598, pp. 671–680, 1983.",
        "[7] L. Di Gaspero, B. McCollum, and A. Schaerf, \"The Second International Timetabling Competition (ITC-2007): Curriculum-based course timetabling (Track 3),\" Tech. Rep., 2007.",
        "[8] L. Perron and V. Furnon, \"OR-Tools,\" Google. https://developers.google.com/optimization/",
        "[9] L. de Moura and S. Ullrich, \"The Lean 4 theorem prover and programming language,\" in Proc. CADE-28, 2021, pp. 625–635.",
        "[10] The mathlib Community, \"The Lean mathematical library,\" in Proc. CPP 2020, ACM, 2020, pp. 367–381.",
    ]
    for rf in refs:
        add_body(doc, rf, indent=False, space_after=4.5)

    # ---------- PHỤ LỤC B ----------
    add_chapter_heading(doc, "PHỤ LỤC B. HƯỚNG DẪN CHẠY ỨNG DỤNG", page_break=False)
    for idx, step in enumerate(
        (
            "Cài đặt Python ≥ 3.11, công cụ uv và Node.js ≥ 18.",
            "Chạy Backend: mở Terminal tại thư mục backend/, chạy `uv sync` rồi `uv run uvicorn app.main:app --reload --port 8000`.",
            "Chạy Frontend: mở Terminal thứ hai tại frontend/, chạy `npm install` rồi `npm run dev` và truy cập http://localhost:5173.",
            "Trải nghiệm nhanh: bấm 'Nạp dữ liệu mẫu (18 lớp)', sau đó bấm 'Xếp lịch tự động (F2)' hoặc 'Xếp lịch Bền vững & Sinh cột (Mở rộng)'.",
            "Kiểm thử & chứng minh: chạy `uv run pytest --cov=timetabler_core --cov-branch --cov-fail-under=85` và `uv run mypy timetabler_core` trong core/; chạy `lake build` trong proofs/.",
            "Triển khai Web: xem hướng dẫn chi tiết cho Vercel (khuyến nghị), Cloudflare Pages và Docker Compose trong README.md.",
        ),
        start=1,
    ):
        add_body(doc, f"{idx}. {step}", indent=False, space_after=3.5)

    doc.save(str(OUT_DOCX))
    print(f"Saved DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
