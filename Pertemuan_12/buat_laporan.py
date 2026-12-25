#!/usr/bin/env python3
"""Membuat Laporan_Pertemuan_12_QoS_ABR.docx dari hasil pengukuran final.

Jalankan setelah praktikum_12.py dan buat_grafik.py:

    python buat_laporan.py

Data dibaca dari folder hasil/ sehingga angka laporan selalu mengikuti hasil
pengukuran terakhir. Hanya membutuhkan python-docx.
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parent
HASIL = BASE / "hasil"
HLS_DIR = BASE / "hls_input"
OUTPUT = BASE / "Laporan_Pertemuan_12_QoS_ABR.docx"

NAVY = RGBColor(0x1F, 0x3A, 0x5F)
BLUE = RGBColor(0x2E, 0x74, 0xB5)
DARK = RGBColor(0x21, 0x25, 0x29)
GRAY = RGBColor(0x5F, 0x6B, 0x7A)
RED = RGBColor(0xA6, 0x1B, 0x1B)
GREEN = RGBColor(0x1E, 0x6B, 0x47)

NAVY_HEX = "1F3A5F"
ZEBRA_HEX = "EEF4FA"
BORDER_HEX = "B8C7D9"
CODE_FILL = "F3F5F7"

doc = Document()
TABLE_NO = 0
FIGURE_NO = 0


# ---------------------------------------------------------------------------
# Format angka Indonesia dan pembacaan data
# ---------------------------------------------------------------------------

def fnum(value, decimals: int = 2) -> str:
    if value is None or value == "":
        return "—"
    number = float(value)
    text = f"{number:,.{decimals}f}"
    return text.translate(str.maketrans({",": ".", ".": ","}))


def read_json(name: str):
    return json.loads((HASIL / name).read_text(encoding="utf-8"))


HLS = read_json("analisis_hls.json")
HLS_BY = {item["varian"]: item for item in HLS["varian"]}
PING = read_json("ping_normal.json")
BENCH = read_json("benchmark_ringkasan.json")
VLC_SUM = read_json("vlc_ringkasan.json")
RUNS_NORMAL = read_json("vlc_normal_runs.json")
RUNS_TERBATAS = read_json("vlc_terbatas_runs.json")
QOS = {row["kondisi"]: row for row in read_json("tabel_qos.json")}

BN = BENCH["normal"]
BT = BENCH["terbatas"]
S720_N = BN["uji_720p_seg_001"]
S720_T = BT["uji_720p_seg_001"]
VN = VLC_SUM["normal"]
VT = VLC_SUM["terbatas"]
H360, H480, H720 = HLS_BY["360p"], HLS_BY["480p"], HLS_BY["720p"]


# ---------------------------------------------------------------------------
# Utilitas dokumen
# ---------------------------------------------------------------------------

def set_run_font(run, name: str = "Calibri", size: float | None = None,
                 color: RGBColor | None = None, bold: bool | None = None,
                 italic: bool | None = None) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:cs"), name)
    if size is not None:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_rich(paragraph, text: str, size: float | None = None,
             color: RGBColor | None = None, bold: bool = False,
             italic: bool = False, font_name: str = "Calibri") -> None:
    """Tambahkan teks; **teks** menjadi bold inline."""
    parts = str(text).split("**")
    for index, part in enumerate(parts):
        if not part:
            continue
        run = paragraph.add_run(part)
        set_run_font(
            run,
            name=font_name,
            size=size,
            color=color,
            bold=bold or (index % 2 == 1),
            italic=italic,
        )


PPR_ORDER = (
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl",
    "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens",
    "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE",
    "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind",
    "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
    "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
    "sectPr", "pPrChange",
)
TBLPR_ORDER = (
    "tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
    "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders",
    "shd", "tblLayout", "tblCellMar", "tblLook", "tblCaption", "tblDescription",
    "tblPrChange",
)
TCPR_ORDER = (
    "cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap",
    "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark", "headers", "cellIns",
    "cellDel", "cellMerge", "tcPrChange",
)


def insert_ordered(parent, child, order: tuple[str, ...]) -> None:
    """Sisipkan child sesuai urutan elemen OOXML agar dokumen valid di Word."""
    local = child.tag.rsplit("}", 1)[-1]
    rank = order.index(local)
    for index, existing in enumerate(list(parent)):
        existing_local = existing.tag.rsplit("}", 1)[-1]
        existing_rank = order.index(existing_local) if existing_local in order else 999
        if existing_rank > rank:
            parent.insert(index, child)
            return
    parent.append(child)


def shade_paragraph(paragraph, fill: str) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    old = ppr.find(qn("w:shd"))
    if old is not None:
        ppr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    insert_ordered(ppr, shd, PPR_ORDER)


def border_paragraph(paragraph, edge: str = "bottom", color: str = "B8C7D9",
                     size: int = 6, space: int = 4) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = ppr.find(qn("w:pBdr"))
    if pbdr is None:
        pbdr = OxmlElement("w:pBdr")
        insert_ordered(ppr, pbdr, PPR_ORDER)
    element = OxmlElement(f"w:{edge}")
    element.set(qn("w:val"), "single")
    element.set(qn("w:sz"), str(size))
    element.set(qn("w:space"), str(space))
    element.set(qn("w:color"), color)
    pbdr.append(element)


def configure_styles() -> None:
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.font.color.rgb = DARK
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), "Calibri")
    pf = normal.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.space_after = Pt(6)
    pf.line_spacing = 1.15

    h1 = styles["Heading 1"]
    h1.font.name = "Calibri"
    h1.font.size = Pt(14)
    h1.font.bold = True
    h1.font.color.rgb = NAVY
    h1.paragraph_format.space_before = Pt(16)
    h1.paragraph_format.space_after = Pt(8)
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h1.paragraph_format.line_spacing = 1.0

    h2 = styles["Heading 2"]
    h2.font.name = "Calibri"
    h2.font.size = Pt(12)
    h2.font.bold = True
    h2.font.color.rgb = BLUE
    h2.paragraph_format.space_before = Pt(11)
    h2.paragraph_format.space_after = Pt(4)
    h2.paragraph_format.keep_with_next = True
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h2.paragraph_format.line_spacing = 1.0

    h3 = styles["Heading 3"]
    h3.font.name = "Calibri"
    h3.font.size = Pt(11)
    h3.font.bold = True
    h3.font.color.rgb = NAVY
    h3.paragraph_format.space_before = Pt(8)
    h3.paragraph_format.space_after = Pt(3)
    h3.paragraph_format.keep_with_next = True

    for style_name in ("Heading 1", "Heading 2", "Heading 3"):
        rpr = styles[style_name].element.get_or_add_rPr()
        rfonts = rpr.get_or_add_rFonts()
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rfonts.set(qn(attr), "Calibri")
        color = rpr.find(qn("w:color"))
        if color is not None:
            rpr.remove(color)


def add_line_field(paragraph, instruction: str, placeholder: str = "1") -> None:
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), instruction)
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = placeholder
    run.append(text)
    field.append(run)
    paragraph._p.append(field)


def configure_page() -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.top_margin = Cm(2.3)
    section.bottom_margin = Cm(2.2)
    section.header_distance = Cm(1.1)
    section.footer_distance = Cm(1.1)
    section.different_first_page_header_footer = True

    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_after = Pt(2)
    run = hp.add_run("Praktikum Sistem Multimedia  |  Pertemuan 12")
    set_run_font(run, size=8, color=GRAY, italic=True)
    border_paragraph(hp, "bottom", color="D4DCE5", size=4, space=3)

    footer = section.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = fp.add_run("Halaman ")
    set_run_font(run, size=8.5, color=GRAY)
    add_line_field(fp, "PAGE")


def h1(number: int, title: str) -> None:
    p = doc.add_paragraph(style="Heading 1")
    run = p.add_run(f"{number}. {title}")
    set_run_font(run, name="Calibri", size=14, color=NAVY, bold=True)
    border_paragraph(p, "bottom", color="B8C7D9", size=6, space=3)


def h2(title: str) -> None:
    p = doc.add_paragraph(style="Heading 2")
    run = p.add_run(title)
    set_run_font(run, name="Calibri", size=12, color=BLUE, bold=True)


def body(text: str, space_after: float = 6, align=WD_ALIGN_PARAGRAPH.JUSTIFY) -> None:
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    add_rich(p, text)


def bullet(text: str, level: int = 0, marker: str = "•", space_after: float = 3) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    indent = 0.65 + 0.55 * level
    p.paragraph_format.left_indent = Cm(indent)
    p.paragraph_format.first_line_indent = Cm(-0.45)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.08
    add_rich(p, marker + "\t" + text, size=10.5)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(indent))


def numbered(items: list[str]) -> None:
    for index, text in enumerate(items, start=1):
        bullet(text, marker=f"{index}.", space_after=4)


def callout(title: str, text: str, fill: str = "EAF2FA", border_color: str = "2E74B5") -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Cm(0.25)
    p.paragraph_format.right_indent = Cm(0.15)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(9)
    p.paragraph_format.line_spacing = 1.08
    shade_paragraph(p, fill)
    border_paragraph(p, "left", color=border_color, size=18, space=6)
    run = p.add_run(title + " ")
    set_run_font(run, size=10, color=NAVY, bold=True)
    add_rich(p, text, size=10)


def add_code(text: str, size: float = 8.0) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(0.3)
    p.paragraph_format.right_indent = Cm(0.15)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.0
    shade_paragraph(p, CODE_FILL)
    border_paragraph(p, "left", color="9FB3C8", size=12, space=5)
    lines = text.strip("\n").splitlines()
    for index, line in enumerate(lines):
        run = p.add_run(line if line else " ")
        set_run_font(run, name="Consolas", size=size, color=RGBColor(0x1F, 0x29, 0x37))
        if index < len(lines) - 1:
            run.add_break()


def set_cell_margins(table, top=45, left=80, bottom=45, right=80) -> None:
    tblpr = table._tbl.tblPr
    old = tblpr.find(qn("w:tblCellMar"))
    if old is not None:
        tblpr.remove(old)
    mar = OxmlElement("w:tblCellMar")
    for side, width in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        element = OxmlElement(f"w:{side}")
        element.set(qn("w:w"), str(width))
        element.set(qn("w:type"), "dxa")
        mar.append(element)
    insert_ordered(tblpr, mar, TBLPR_ORDER)


def set_table_borders(table, color: str = BORDER_HEX, size: int = 4) -> None:
    tblpr = table._tbl.tblPr
    old = tblpr.find(qn("w:tblBorders"))
    if old is not None:
        tblpr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), str(size))
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)
        borders.append(element)
    insert_ordered(tblpr, borders, TBLPR_ORDER)


def shade_cell(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    old = tcpr.find(qn("w:shd"))
    if old is not None:
        tcpr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    insert_ordered(tcpr, shd, TCPR_ORDER)


def set_cell_text(cell, text, *, size: float, bold: bool = False,
                  color: RGBColor | None = None, align=WD_ALIGN_PARAGRAPH.LEFT) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.0
    add_rich(p, "" if text is None else str(text), size=size, bold=bold, color=color or DARK)


def add_table(headers: list[str], rows: list[list], widths: list[float], *,
              caption: str | None = None, aligns: list | None = None,
              size: float = 8.8, header_size: float = 8.8,
              first_col_bold: bool = False, note: str | None = None,
              zebra: bool = True) -> None:
    global TABLE_NO
    if caption:
        TABLE_NO += 1
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(6)
        cp.paragraph_format.space_after = Pt(4)
        cp.paragraph_format.keep_with_next = True
        run = cp.add_run(f"Tabel {TABLE_NO}. ")
        set_run_font(run, size=9.5, color=NAVY, bold=True)
        add_rich(cp, caption, size=9.5, color=NAVY, bold=True)

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    set_cell_margins(table)

    header_row = table.rows[0]
    trpr = header_row._tr.get_or_add_trPr()
    trpr.append(OxmlElement("w:cantSplit"))
    header_flag = OxmlElement("w:tblHeader")
    trpr.append(header_flag)
    for idx, label in enumerate(headers):
        cell = header_row.cells[idx]
        cell.width = Cm(widths[idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade_cell(cell, NAVY_HEX)
        set_cell_text(cell, label, size=header_size, bold=True,
                      color=RGBColor(0xFF, 0xFF, 0xFF), align=WD_ALIGN_PARAGRAPH.CENTER)

    if aligns is None:
        aligns = [WD_ALIGN_PARAGRAPH.CENTER] * len(headers)
    for ridx, row in enumerate(rows, start=1):
        cells = table.add_row().cells
        trpr = table.rows[-1]._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))
        fill = ZEBRA_HEX if zebra and ridx % 2 == 0 else "FFFFFF"
        for cidx, value in enumerate(row):
            cell = cells[cidx]
            cell.width = Cm(widths[cidx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            shade_cell(cell, fill)
            set_cell_text(
                cell,
                value,
                size=size,
                bold=first_col_bold and cidx == 0,
                align=aligns[cidx],
            )

    for idx, width in enumerate(widths):
        table.columns[idx].width = Cm(width)
    tblw = table._tbl.tblPr.find(qn("w:tblW"))
    if tblw is not None:
        tblw.set(qn("w:type"), "dxa")
        tblw.set(qn("w:w"), str(int(sum(widths) * 567)))

    if note:
        np = doc.add_paragraph()
        np.paragraph_format.space_before = Pt(2)
        np.paragraph_format.space_after = Pt(6)
        np.paragraph_format.line_spacing = 1.0
        np.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_rich(np, note, size=8, color=GRAY, italic=True)
    else:
        spacer = doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(2)
        spacer.paragraph_format.line_spacing = 0.7


def add_figure(filename: str, caption: str, width_cm: float = 15.7) -> None:
    global FIGURE_NO
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(HASIL / filename), width=Cm(width_cm))

    FIGURE_NO += 1
    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(9)
    cp.paragraph_format.line_spacing = 1.0
    run = cp.add_run(f"Gambar {FIGURE_NO}. ")
    set_run_font(run, size=9, color=NAVY, bold=True)
    add_rich(cp, caption, size=9, color=GRAY, italic=True)


# ---------------------------------------------------------------------------
# Halaman judul, daftar isi, dan bagian awal
# ---------------------------------------------------------------------------

def build_cover() -> None:
    for _ in range(2):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    add_rich(p, "PRAKTIKUM SISTEM MULTIMEDIA", size=15, color=NAVY, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(18)
    add_rich(p, "Laporan Hasil Praktikum", size=13, color=DARK)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    add_rich(p, "PERTEMUAN 12", size=28, color=NAVY, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    add_rich(p, "Analisis QoS dan Adaptive Bitrate (ABR) Streaming", size=16, color=DARK, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    add_rich(p, "──────────", size=11, color=BLUE, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(42)
    add_rich(p, "Disusun untuk memenuhi tugas Praktikum Sistem Multimedia", size=11, color=GRAY, italic=True)

    table = doc.add_table(rows=4, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    identities = [("Nama", "........................................"),
                  ("NIM", "........................................"),
                  ("Kelas", "........................................"),
                  ("Tanggal", "........................................")]
    for idx, (label, value) in enumerate(identities):
        row = table.rows[idx]
        widths = [2.1, 0.4, 6.0]
        for cidx, (text, width) in enumerate(zip((label, ":", value), widths)):
            cell = row.cells[cidx]
            cell.width = Cm(width)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_rich(p, text, size=11, color=DARK)
    for idx, width in enumerate([2.1, 0.4, 6.1]):
        table.columns[idx].width = Cm(width)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(210)
    p.paragraph_format.space_after = Pt(0)
    add_rich(p, "INSTITUT TEKNOLOGI GARUT", size=12, color=NAVY, bold=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    add_rich(p, "Program Studi Teknik Informatika", size=11, color=DARK)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    add_rich(p, "2026", size=11, color=DARK, bold=True)

    doc.add_page_break()


def build_toc() -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(16)
    add_rich(p, "DAFTAR ISI", size=14, color=NAVY, bold=True)
    border_paragraph(p, "bottom", color="B8C7D9", size=8, space=4)

    entries = [
        "1. Tujuan Praktikum",
        "2. Dasar Teori",
        "3. Alat dan Bahan",
        "4. Alur Pengujian QoS dan ABR",
        "5. Langkah-langkah Praktikum",
        "6. Hasil Pengukuran",
        "7. Analisis QoS dan Perilaku ABR",
        "8. Rekomendasi Konfigurasi Streaming",
        "9. Penyelesaian Tugas dan Latihan",
        "10. Kesimpulan",
        "11. Lampiran",
    ]
    for entry in entries:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(9)
        p.paragraph_format.left_indent = Cm(0.2)
        add_rich(p, entry, size=11, color=DARK)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    add_rich(
        p,
        "Catatan: seluruh angka dalam laporan ini berasal dari hasil pengukuran ulang "
        "terhadap berkas HLS aktual di folder hls_input/, bukan dari contoh angka pada "
        "modul. Berkas data mentah tersedia di folder hasil/.",
        size=9.5, color=GRAY, italic=True,
    )
    doc.add_page_break()


def build_section_1() -> None:
    h1(1, "Tujuan Praktikum")
    body(
        "Praktikum Pertemuan 12 membahas Quality of Service (QoS) pada streaming multimedia "
        "dan perilaku Adaptive Bitrate (ABR) ketika bandwidth jaringan berubah. Pengujian "
        "dilakukan terhadap paket HLS hasil Pertemuan 11 yang terdiri atas tiga varian "
        "resolusi, yaitu 360p, 480p, dan 720p."
    )
    body("Tujuan praktikum ini adalah:")
    numbered([
        "mengukur parameter QoS streaming, meliputi latency, throughput/bitrate, jitter, "
        "buffering, dan packet atau frame loss;",
        "membandingkan QoS pada kondisi jaringan normal dan kondisi bandwidth terbatas 1 Mbps;",
        "mengamati perilaku ABR, khususnya varian yang diminta dan perubahan resolusi yang "
        "benar-benar terjadi selama pemutaran;",
        "menjelaskan hubungan antara throughput jaringan, pemilihan bitrate oleh pemutar, "
        "dan kelangsungan pemutaran (rebuffering/stall);",
        "menyusun rekomendasi konfigurasi segmentasi, tangga bitrate, master playlist, dan "
        "mekanisme ABR yang lebih sesuai untuk koneksi terbatas.",
    ])
    body(
        "Seluruh pengukuran dijalankan secara terotomasi dan dapat direproduksi melalui "
        "praktikum_12.py. VLC dijalankan secara headless (tanpa jendela GUI) melalui remote "
        "control, kemudian statistik internal dan posisi waktu putarnya direkam."
    )


def build_section_2() -> None:
    h1(2, "Dasar Teori")
    h2("2.1 HTTP Live Streaming (HLS) dan Master Playlist")
    body(
        "HLS membagi konten video menjadi segmen-segmen kecil berformat MPEG-TS yang "
        "didaftarkan dalam media playlist (.m3u8). Setiap segmen memiliki atribut EXTINF "
        "(durasi) dan dapat diunduh melalui HTTP. Sebuah master playlist berisi beberapa "
        "EXT-X-STREAM-INF yang menunjukkan lokasi media playlist tiap varian beserta "
        "atribut BANDWIDTH dan RESOLUTION. Pemutar memilih salah satu varian berdasarkan "
        "estimasi bandwidth, isi buffer, dan kebijakan ABR yang digunakan."
    )
    body(
        "Atribut BANDWIDTH pada master playlist menyatakan kebutuhan bitrate puncak suatu "
        "varian, termasuk audio dan overhead kontainer, bukan sekadar rata-rata video. Jika "
        "nilai ini lebih rendah daripada puncak segmen aktual, pemutar dapat memperkirakan "
        "kebutuhan bandwidth terlalu rendah dan memilih varian yang terlalu berat."
    )

    h2("2.2 Quality of Service (QoS) Streaming")
    body(
        "QoS streaming tidak dapat diwakili oleh satu angka throughput saja. Beberapa "
        "parameter yang saling terkait adalah latency, bitrate efektif, jitter, kehilangan "
        "paket, serta kemampuan pemutar menjaga buffer tetap terisi. Latency adalah waktu "
        "tunda dari permintaan hingga respons atau data diterima. Pada pengujian ICMP, "
        "latency diukur sebagai round-trip time (RTT). Jitter menggambarkan variasi latency "
        "antarpaket atau antarpermintaan dan dihitung sebagai rata-rata selisih absolut RTT "
        "berurutan:"
    )
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(7)
    add_rich(p, "J = Σ |RTTᵢ − RTTᵢ₋₁| / (n − 1),  i = 2 … n", size=11, color=NAVY, bold=True, italic=True)
    body(
        "Throughput dihitung dari jumlah byte yang diterima dibagi waktu unduh. Untuk "
        "menilai apakah satu segmen dapat diputar secara real-time, throughput perlu "
        "dibandingkan dengan durasi media segmen tersebut. Rasio waktu unduh terhadap durasi "
        "media lebih besar dari 1 berarti segmen datang lebih lambat daripada waktu yang "
        "dibutuhkan untuk memutarnya; tanpa buffer yang cukup, kondisi ini memicu stall "
        "(rebuffering)."
    )

    h2("2.3 Adaptive Bitrate (ABR)")
    body(
        "ABR berupaya memilih bitrate tertinggi yang masih dapat dipertahankan agar "
        "pemutaran berlanjut tanpa terputus. Pemilihan biasanya mempertimbangkan estimasi "
        "throughput, tingkat pengisian buffer, dan riwayat unduhan segmen. Pada kondisi "
        "jaringan memburuk, pemutar seharusnya menurunkan varian; pada jaringan longgar, "
        "pemutar menaikkan varian secara bertahap. Perpindahan tidak harus selalu melewati "
        "semua varian, tetapi lompatan langsung dari varian terendah ke varian tinggi dapat "
        "berisiko jika estimasi throughput terlalu optimistis atau segmen terlalu panjang."
    )

    h2("2.4 Pembatasan Bandwidth per Respons")
    body(
        "Server throttle pada modul membatasi kecepatan pengiriman setiap chunk agar satu "
        "respons tidak melebihi 1 Mbps. Pembatasan dihitung dari ukuran chunk dibagi batas "
        "byte per detik, lalu server menidurkan thread selama kelebihan waktu tersebut. "
        "Mekanisme ini membatasi tiap respons/koneksi, bukan total bandwidth seluruh koneksi "
        "yang dibuka pemutar, sehingga perlu dipahami sebagai simulasi bandwidth terbatas "
        "sederhana dan bukan pengganti network emulator yang mengatur antrean agregat."
    )


def build_section_3() -> None:
    h1(3, "Alat dan Bahan")
    body(
        "Pengujian menggunakan perangkat lunak yang tersedia di lingkungan praktikum. "
        "Bahan utama adalah salinan berkas HLS Pertemuan 11 yang ditempatkan di "
        "hls_input/, meliputi master playlist, tiga media playlist, dan 30 segmen MPEG-TS."
    )
    add_table(
        ["Kategori", "Alat/Bahan", "Fungsi dalam Praktikum"],
        [
            ["Perangkat lunak", "Python 3.14.10 (pustaka standar)",
             "Menjalankan server HTTP, server throttle, benchmark unduhan segmen, pengolahan JSON/CSV, dan otomasi pengukuran."],
            ["Pemutar", "VLC 3.0.24 (cvlc)",
             "Memutar HLS secara headless dengan output dummy; statistik diambil melalui remote control TCP (stats dan get_time)."],
            ["Media uji", "Paket HLS Pertemuan 11",
             "master.m3u8, playlist 360p/480p/720p, dan 30 segmen .ts; disalin ke hls_input/ tanpa di-encode ulang."],
            ["Jaringan normal", "Antarmuka loopback 127.0.0.1",
             "Baseline throughput dan latency lokal tanpa pembatasan buatan."],
            ["Jaringan terbatas", "throttle_server.py (1 Mbps)",
             "Membatasi kecepatan kirim setiap respons HTTP menjadi 1.000.000 bit/detik."],
            ["Jaringan eksternal", "Perintah ping ke 1.1.1.1",
             "Mengirim 20 paket ICMP untuk memperoleh RTT, packet loss, dan estimasi jitter."],
            ["Pelaporan", "Pillow dan python-docx",
             "Membuat enam grafik PNG dari data terukur serta menyusun laporan .docx."],
        ],
        [2.9, 4.6, 8.5],
        caption="Alat dan bahan pengujian QoS serta ABR.",
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        size=8.7,
        first_col_bold=True,
    )


def build_section_4() -> None:
    h1(4, "Alur Pengujian QoS dan ABR")
    body(
        "Alur pengujian disusun agar kondisi normal dan terbatas diperlakukan sama, kecuali "
        "pada mekanisme pembatasan bandwidth. Setiap kondisi diuji tiga kali selama 15 detik "
        "untuk pemutaran VLC, ditambah benchmark unduhan seluruh segmen 360p dan satu "
        "segmen 720p."
    )
    numbered([
        "Menyalin paket HLS Pertemuan 11 ke folder hls_input/ dan menambahkan throttle_server.py.",
        "Menjalankan server HTTP normal, lalu mengukur ping eksternal, waktu unduh segmen, "
        "jumlah byte, TTFB, dan throughput.",
        "Memutar master.m3u8 dengan VLC headless selama 15 detik, tiga kali, sambil merekam "
        "statistik VLC, log permintaan server, dan posisi waktu putar.",
        "Menghentikan server normal dan menjalankan throttle_server.py pada port 8000.",
        "Mengulang benchmark segmen serta tiga kali pemutaran VLC pada kondisi terbatas, "
        "lalu memeriksa varian yang diminta dan resolusi yang terdeteksi pada log decoder.",
        "Mengolah seluruh data menjadi tabel QoS, grafik, analisis, dan rekomendasi konfigurasi.",
    ])
    add_figure(
        "grafik_struktur_folder.png",
        "Struktur folder Pertemuan_12 beserta berkas input, skrip, dan hasil pengukuran.",
        width_cm=15.5,
    )


def build_section_5() -> None:
    h1(5, "Langkah-langkah Praktikum")

    h2("5.1 Menyiapkan Folder dan Input HLS")
    body(
        "Folder Pertemuan_12 berisi hls_input/ (master.m3u8, tiga folder varian, dan "
        "throttle_server.py), praktikum_12.py, buat_grafik.py, buat_laporan.py, serta "
        "folder hasil/. Berkas HLS diambil dari Pertemuan 11 agar pengujian menggunakan "
        "konten yang sama dengan praktikum sebelumnya. Seluruh langkah otomatis dijalankan "
        "dari folder Pertemuan_12 dengan perintah berikut."
    )
    add_code("cd Pertemuan_12\npython praktikum_12.py\npython buat_grafik.py\npython buat_laporan.py")

    h2("5.2 Praktik 1: Pengukuran QoS Jaringan Normal")
    body(
        "Server normal dijalankan dari folder hls_input menggunakan modul http.server "
        "Python pada port 8000. VLC kemudian memutar master.m3u8. Pada VLC berjendela, "
        "statistik dapat dilihat melalui Tools > Media Information > Statistics; pada "
        "pengujian ini VLC dijalankan tanpa jendela dan statistik diambil melalui remote "
        "control TCP."
    )
    add_code(
        "cd hls_input\npython -m http.server 8000\n\n"
        "# terminal lain: kendali VLC headless\n"
        "cvlc -I rc --rc-host 127.0.0.1:4212 --vout=dummy --aout=dummy \\\n"
        "     --no-video-title-show -vv\n\n"
        "# perintah pada remote control VLC\n"
        "add http://127.0.0.1:8000/master.m3u8\n"
        "stats\n"
        "get_time"
    )
    body(
        "Praktikum_12.py menjalankan VLC, mengirim perintah add, lalu mengambil get_time "
        "setiap 0,5 detik selama 15 detik. Perintah stats diambil pada akhir jendela untuk "
        "mencatat demux bytes read, demux bitrate, video decoded, frames displayed, frames "
        "lost, audio decoded, buffers played, dan buffers lost. Log permintaan server juga "
        "direkam untuk mengetahui varian dan urutan segmen yang benar-benar diminta."
    )

    h2("5.3 Praktik 2: Simulasi Bandwidth Terbatas")
    body(
        "Kondisi terbatas dibuat dengan menjalankan throttle_server.py pada port yang sama. "
        "Server ini mengubah kecepatan pengiriman file menjadi maksimum 1 Mbps per respons. "
        "Cuplikan inti mekanismenya adalah sebagai berikut; berkas lengkap berada di "
        "hls_input/throttle_server.py."
    )
    add_code(
        "LIMIT_MBPS = 1\n"
        "LIMIT_BYTES_PER_SECOND = LIMIT_MBPS * 1_000_000 / 8\n"
        "CHUNK_SIZE = 16 * 1024\n\n"
        "# di dalam ThrottleHandler.copyfile()\n"
        "chunk = source.read(CHUNK_SIZE)\n"
        "outputfile.write(chunk)\n"
        "elapsed = time.monotonic() - start_time\n"
        "expected_time = len(chunk) / LIMIT_BYTES_PER_SECOND\n"
        "delay = expected_time - elapsed\n"
        "if delay > 0:\n"
        "    time.sleep(delay)"
    )
    body(
        "Server throttle dijalankan dengan python throttle_server.py dari folder hls_input. "
        "Setelah server aktif, langkah pemutaran dan pengambilan statistik diulang persis "
        "seperti kondisi normal."
    )

    h2("5.4 Praktik 3: Pengukuran QoS Terbatas dan Pengamatan ABR")
    body(
        "Pada kondisi normal dan terbatas, perilaku ABR diamati dari dua sumber. Pertama, "
        "log permintaan server menunjukkan varian mana yang diminta dan pada detik ke berapa. "
        "Kedua, log decoder VLC memuat baris Reinit context to WIDTHxHEIGHT ketika resolusi "
        "video berubah. Resolusi 640×368 yang dilaporkan decoder dipetakan ke varian nominal "
        "360p karena merupakan hasil pembulatan tinggi H.264 pada perangkat pengujian."
    )

    h2("5.5 Praktik 4: Pengukuran Ping, Benchmark, dan Rekap QoS")
    body(
        "Pengukuran ping dijalankan pada kondisi jaringan normal dengan perintah berikut. "
        "Ping tidak diulang di bawah server throttle karena throttle hanya membatasi lalu "
        "lintas lokal menuju server HLS, bukan jalur ICMP menuju 1.1.1.1."
    )
    add_code("ping -c 20 -W 2 1.1.1.1\n# Windows: ping -n 20 1.1.1.1")
    body(
        "Nilai RTT tiap paket dihitung rata-rata, minimum, maksimum, dan jitter-nya dengan "
        "rumus selisih absolut berurutan. Di luar ping, praktikum_12.py juga mengukur waktu "
        "unduh dan throughput setiap segmen 360p serta segmen 720p seg_001.ts, lalu "
        "menyusun tabel QoS pada hasil/tabel_qos.csv."
    )

    h2("5.6 Praktik 5 dan 6: Analisis serta Rekomendasi")
    body(
        "Data JSON/CSV diolah menjadi enam grafik dan tabel perbandingan. Analisis "
        "menghubungkan throughput jaringan, pilihan varian ABR, waktu unduh segmen, dan "
        "stall yang teramati pada pemutaran VLC. Rekomendasi disusun untuk tiga aspek: "
        "durasi segmen, jumlah/tangga bitrate dan atribut BANDWIDTH, serta logika ABR dan "
        "metode pengujian."
    )


def build_section_6() -> None:
    h1(6, "Hasil Pengukuran")
    body(
        "Seluruh hasil berikut berasal dari satu rangkaian pengukuran final yang dijalankan "
        "pada 25 Desember 2026 menggunakan paket HLS aktual di hls_input/. Data mentah "
        "tersimpan sebagai JSON/CSV di folder hasil/, sedangkan ringkasan grafiknya "
        "ditampilkan pada subbab berikut."
    )

    h2("6.1 Karakteristik Varian HLS dan Master Playlist")
    rows = []
    for key in ("360p", "480p", "720p"):
        h = HLS_BY[key]
        rows.append([
            key,
            h["resolusi_master"].replace("x", "×"),
            fnum(h["bandwidth_master_bps"], 0),
            str(h["jumlah_segmen"]),
            fnum(h["total_durasi_s"], 3),
            fnum(h["total_ukuran_mib"], 3),
            fnum(h["bitrate_rata_kbps"], 1),
            fnum(h["bitrate_puncak_kbps"], 1),
        ])
    add_table(
        ["Varian", "Resolusi", "BANDWIDTH master (bps)", "Segmen", "Durasi total (s)",
         "Ukuran (MiB)", "Rata-rata aktual (kbps)", "Puncak aktual (kbps)"],
        rows,
        [1.6, 1.65, 2.2, 1.55, 1.9, 2.0, 2.45, 2.65],
        caption="Ringkasan karakteristik varian HLS pada berkas Pertemuan 11.",
        note="Sumber: hasil/analisis_hls.csv. Rata-rata dan puncak dihitung dari ukuran tiap segmen dibagi durasi EXTINF-nya.",
        size=8.5,
    )
    add_figure(
        "grafik_bitrate_hls.png",
        "Perbandingan BANDWIDTH master, bitrate rata-rata aktual, dan bitrate puncak tiap varian.",
    )
    body(
        f"Ketiga varian memiliki 10 segmen dengan total durasi {fnum(H360['total_durasi_s'], 3)} detik. "
        f"Ukuran total paket meningkat dari {fnum(H360['total_ukuran_mib'], 3)} MiB (360p), "
        f"{fnum(H480['total_ukuran_mib'], 3)} MiB (480p), hingga {fnum(H720['total_ukuran_mib'], 3)} MiB (720p). "
        f"Bitrate rata-rata aktual masing-masing adalah {fnum(H360['bitrate_rata_kbps'], 1)} kbps, "
        f"{fnum(H480['bitrate_rata_kbps'], 1)} kbps, dan {fnum(H720['bitrate_rata_kbps'], 1)} kbps."
    )
    below = [100 * (1 - h["bitrate_rata_kbps"] / (h["bandwidth_master_bps"] / 1000)) for h in (H360, H480, H720)]
    above = [100 * (h["bitrate_puncak_kbps"] / (h["bandwidth_master_bps"] / 1000) - 1) for h in (H360, H480, H720)]
    body(
        f"Rata-rata aktual berada {fnum(min(below), 1)}–{fnum(max(below), 1)}% di bawah nilai BANDWIDTH master "
        f"(1, 1,6, dan 2,8 Mbps). Namun bitrate puncak justru {fnum(min(above), 1)}–{fnum(max(above), 1)}% "
        f"di atas nilai yang dideklarasikan, yaitu {fnum(H360['bitrate_puncak_kbps'], 1)} kbps, "
        f"{fnum(H480['bitrate_puncak_kbps'], 1)} kbps, dan {fnum(H720['bitrate_puncak_kbps'], 1)} kbps. "
        "Puncak tersebut terjadi pada seg_001.ts yang berdurasi singkat (4,171 detik) untuk ketiga varian."
    )
    over6 = sum(1 for seg in H360["segmen"] if seg["durasi_s"] > 6.0)
    body(
        f"Durasi segmen terpanjang adalah {fnum(H360['durasi_segmen_maks_s'], 3)} detik, lebih panjang dari "
        f"rekomendasi umum 4–6 detik. Sebanyak {over6} dari 10 segmen berdurasi di atas 6 detik "
        "(pola 8,342 detik dan 4,171 detik). Media playlist menetapkan EXT-X-TARGETDURATION sebesar 8, "
        "sedangkan puncak bitrate terjadi pada segmen pendek dengan rasio bitrate tinggi."
    )

    h2("6.2 Latency dan Jitter Ping")
    add_figure(
        "grafik_ping_rtt.png",
        f"RTT 20 paket ping ke 1.1.1.1 (rata-rata {fnum(PING['rata_ms'], 2)} ms; jitter {fnum(PING['jitter_estimasi_ms'], 2)} ms).",
    )
    body(
        f"Ping 20 paket ke 1.1.1.1 diterima seluruhnya ({PING['paket_diterima']} dari {PING['paket_dikirim']} paket, "
        f"packet loss {fnum(PING['packet_loss_persen'], 0)}%). RTT minimum {fnum(PING['min_ms'], 3)} ms, "
        f"rata-rata {fnum(PING['rata_ms'], 3)} ms, maksimum {fnum(PING['max_ms'], 3)} ms, dan mdev {fnum(PING['mdev_ms'], 3)} ms. "
        f"Estimasi jitter dari rata-rata |RTTᵢ − RTTᵢ₋₁| adalah {fnum(PING['jitter_estimasi_ms'], 3)} ms."
    )
    body(
        "Ping mengukur jalur internet menuju 1.1.1.1, bukan jalur lokal menuju server HLS. Nilainya dipakai "
        "sebagai gambaran latency/jitter eksternal pada kondisi normal. Pada kondisi throttle, ping tidak "
        "diulang karena throttle_server.py hanya membatasi respons HTTP dari server lokal; sebagai gantinya, "
        "latency dan jitter jalur HLS didekati dari waktu tanggap header respons (TTFB) pada benchmark segmen."
    )

    h2("6.3 Benchmark Unduhan Segmen")
    benchmark_rows = [
        ["Throughput unduh 360p (Mbps)", fnum(BN["throughput_agregat_360p_mbps"], 4), fnum(BT["throughput_agregat_360p_mbps"], 4), "Loopback vs batas 1 Mbps per respons"],
        ["Total unduh 10 segmen 360p (s)", fnum(BN["total_waktu_unduh_360p_s"], 3), fnum(BT["total_waktu_unduh_360p_s"], 3), f"Durasi media {fnum(BN['total_durasi_media_360p_s'], 3)} detik"],
        ["Rasio total unduh / durasi media", fnum(BN["rasio_total_unduh_media"], 4), fnum(BT["rasio_total_unduh_media"], 4), "< 1 berarti lebih cepat dari real-time"],
        ["Rasio terburuk satu segmen 360p", fnum(BN["rasio_terburuk_unduh_media"], 4), fnum(BT["rasio_terburuk_unduh_media"], 4), "> 1 berarti berpotensi stall tanpa buffer"],
        ["TTFB HTTP rata-rata (ms)", fnum(BN["ttfb_rata_ms"], 3), fnum(BT["ttfb_rata_ms"], 3), "Hanya waktu tanggap header respons"],
        ["Jitter TTFB segmen (ms)", fnum(BN["jitter_ttfb_ms"], 3), fnum(BT["jitter_ttfb_ms"], 3), "Rata-rata |TTFBᵢ − TTFBᵢ₋₁|; bukan jitter paket"],
        ["Unduh 720p seg_001 (s)", fnum(S720_N["total_ms"] / 1000, 3), fnum(S720_T["total_ms"] / 1000, 3), "Durasi media 4,171 detik; 2.043.560 byte"],
        ["Throughput 720p seg_001 (Mbps)", fnum(S720_N["throughput_mbps"], 4), fnum(S720_T["throughput_mbps"], 4), "Satu segmen 720p, satu koneksi HTTP"],
        ["Rasio unduh 720p seg_001", fnum(S720_N["rasio_unduh_media"], 4), fnum(S720_T["rasio_unduh_media"], 4), "> 1 berarti tidak mungkin real-time"],
    ]
    add_table(
        ["Parameter", "Normal", "Terbatas", "Catatan"],
        benchmark_rows,
        [5.1, 2.35, 2.35, 6.2],
        caption="Hasil benchmark unduhan segmen 360p dan 720p pada kedua kondisi.",
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
        note="Sumber: hasil/benchmark_ringkasan.json, hasil/benchmark_segmen_normal.csv, dan hasil/benchmark_segmen_terbatas.csv.",
        size=8.6,
    )
    add_figure(
        "grafik_benchmark_segmen.png",
        "Throughput agregat dan total waktu unduh 10 segmen 360p pada kondisi normal dan terbatas.",
    )
    body(
        f"Pada loopback normal, 10 segmen 360p (6.317.364 byte) selesai diunduh dalam "
        f"{fnum(BN['total_waktu_unduh_360p_s'], 3)} detik sehingga throughput agregat mencapai "
        f"{fnum(BN['throughput_agregat_360p_mbps'], 4)} Mbps. Rasio waktu unduh terhadap durasi media hanya "
        f"{fnum(BN['rasio_total_unduh_media'], 4)}; segmen 720p seg_001 selesai dalam "
        f"{fnum(S720_N['total_ms'] / 1000, 3)} detik (rasio {fnum(S720_N['rasio_unduh_media'], 4)})."
    )
    body(
        f"Pada kondisi terbatas, throughput 360p terukur {fnum(BT['throughput_agregat_360p_mbps'], 4)} Mbps, "
        f"mendekati batas 1 Mbps (100,8% dari batas; selisih kecil karena pembulatan waktu dan header HTTP). "
        f"Sepuluh segmen memerlukan {fnum(BT['total_waktu_unduh_360p_s'], 3)} detik untuk media "
        f"{fnum(BT['total_durasi_media_360p_s'], 3)} detik, sehingga rasio total {fnum(BT['rasio_total_unduh_media'], 4)}. "
        f"Secara agregat waktu unduh 360p sekitar 13,8% lebih singkat daripada durasi medianya, tetapi rasio segmen terburuk "
        f"{fnum(BT['rasio_terburuk_unduh_media'], 4)} (> 1) menunjukkan bahwa segmen tertentu tetap bisa "
        "terlambat bila tidak ada buffer yang cukup."
    )
    body(
        f"Untuk 720p seg_001, kondisi terbatas memerlukan {fnum(S720_T['total_ms'] / 1000, 3)} detik guna "
        f"mengunduh segmen yang durasi medianya hanya 4,171 detik. Rasionya {fnum(S720_T['rasio_unduh_media'], 4)}, "
        "artinya segmen datang hampir empat kali lebih lambat daripada waktu yang tersedia untuk memutarnya. "
        "Tanpa buffer besar, pemutaran 720p pada batas 1 Mbps pasti tertahan."
    )
    body(
        f"TTFB rata-rata pada kondisi terbatas ({fnum(BT['ttfb_rata_ms'], 3)} ms) justru lebih rendah daripada "
        f"kondisi normal ({fnum(BN['ttfb_rata_ms'], 3)} ms). Ini wajar karena throttle_server.py baru memperlambat "
        "pengiriman body file setelah header dikirim, dan pengukuran TTFB loopback sangat dipengaruhi noise "
        "sistem. Nilai tersebut memperlihatkan bahwa latency awal saja tidak cukup untuk menilai QoS streaming; "
        "waktu selesai unduh segmen dan throughput jauh lebih menentukan."
    )

    h2("6.4 Statistik VLC dan Perilaku ABR")
    vrows = [
        ["Resolusi awal → akhir", "360p → 720p", "360p → 720p", "Dari log decoder VLC; 640×368 dipetakan ke 360p"],
        ["Varian yang diminta", "360p, 720p", "360p, 720p", "480p tidak pernah diminta pada semua run"],
        ["Waktu permintaan 720p", "0–1 detik (rata-rata 0,33)", "7 detik (ketiga run)", "Sejak master.m3u8 diminta"],
        ["Demux bytes read (KiB)", fnum(VN["demux_kib"], 2), fnum(VT["demux_kib"], 2), "Rata-rata tiga run"],
        ["Demux bitrate (kb/s)", fnum(VN["demux_kbps"], 2), fnum(VT["demux_kbps"], 2), "Statistik internal VLC"],
        ["Video decoded", fnum(VN["video_decoded"], 2), fnum(VT["video_decoded"], 2), "Rata-rata tiga run"],
        ["Frames displayed", fnum(VN["frames_displayed"], 2), fnum(VT["frames_displayed"], 2), "Rata-rata tiga run"],
        ["Frames lost", "0", "0,33 (0; 0; 1)", "Rata-rata; rentang per run"],
        ["Audio decoded", fnum(VN["audio_decoded"], 2), fnum(VT["audio_decoded"], 2), "Rata-rata tiga run"],
        ["Audio buffers played", fnum(VN["audio_played"], 2), fnum(VT["audio_played"], 2), "Rata-rata tiga run"],
        ["Audio buffers lost", "0", "0", "Tidak ada buffer audio hilang"],
        ["Lag akhir get_time (s)", fnum(VN["lag_akhir_s"], 2), fnum(VT["lag_akhir_s"], 2), "Waktu dinding akhir dikurangi waktu putar"],
        ["Total durasi stall (s)", "0", fnum(VT["total_durasi_stall_s"], 2), "Plateau get_time ≥ 1,5 detik"],
        ["Stall terpanjang rata-rata (s)", "0", fnum(VT["stall_terlama_s"], 2), "Per run terbatas: 6,069; 6,064; 5,065"],
        ["Jumlah stall per run", "0", fnum(VT["jumlah_stall"], 2), "Run ketiga memiliki dua plateau"],
    ]
    add_table(
        ["Parameter", "Normal", "Terbatas", "Keterangan"],
        vrows,
        [4.35, 3.0, 3.35, 5.3],
        caption="Statistik VLC rata-rata tiga run dan perilaku ABR yang teramati.",
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
        note="Sumber: hasil/vlc_normal_runs.json, hasil/vlc_terbatas_runs.json, hasil/vlc_ringkasan.json, dan log di hasil/log/.",
        size=8.5,
    )
    add_figure(
        "grafik_progres_pemutaran.png",
        "Progres waktu putar VLC terhadap waktu dinding; area oranye menandai stall 6,07 detik pada run pertama kondisi terbatas.",
    )
    body(
        f"Pada kondisi normal, ketiga run memperoleh demux {fnum(VN['demux_kib'], 2)} KiB, "
        f"video decoded {fnum(VN['video_decoded'], 2)}, frames displayed {fnum(VN['frames_displayed'], 2)}, "
        f"dan tidak ada frame atau audio hilang. Lag akhir rata-rata {fnum(VN['lag_akhir_s'], 2)} detik "
        "merupakan waktu startup; tidak ada plateau get_time yang memenuhi ambang stall. VLC memulai dari 360p, "
        "langsung beralih ke 720p pada detik ke-0 sampai ke-1, lalu memutar 720p tanpa stall selama jendela 15 detik."
    )
    body(
        f"Pada kondisi terbatas, lag akhir meningkat menjadi {fnum(VT['lag_akhir_s'], 2)} detik dan total stall "
        f"rata-rata {fnum(VT['total_durasi_stall_s'], 2)} detik. Data per run adalah 6,069 detik (run 1), "
        "6,064 detik (run 2), dan 6,565 detik (run 3). Run 3 terdiri atas plateau awal 1,5 detik serta plateau "
        "utama 5,065 detik, sehingga stall terpanjangnya 5,065 detik; dua run lain masing-masing 6,069 dan 6,064 detik. "
        f"Demux bytes turun menjadi {fnum(VT['demux_kib'], 2)} KiB, frames displayed menjadi "
        f"{fnum(VT['frames_displayed'], 2)} (62,7% dari normal), dan audio buffers played menjadi "
        f"{fnum(VT['audio_played'], 2)}."
    )
    callout(
        "Temuan utama ABR:",
        "Pada kedua kondisi VLC memilih urutan varian yang sama, yaitu 360p lalu 720p, dan tidak pernah "
        "meminta 480p. Pada kondisi terbatas, permintaan 720p baru muncul pada detik ke-7 setelah segmen "
        "360p pertama selesai; setelah itu VLC justru tertahan sekitar 6 detik dan tidak sempat memilih "
        "turun ke varian lebih rendah dalam jendela pengamatan 15 detik. Artinya ABR bereaksi terhadap "
        "kondisi jaringan, tetapi keputusan naik ke 720p terlalu agresif untuk batas 1 Mbps.",
    )
    body(
        f"Perlu dicatat bahwa frames lost pada kondisi terbatas rata-rata hanya {fnum(VT['frames_lost'], 2)} "
        "(0, 0, dan 1 pada tiga run), dan audio buffers lost 0. Gejala utama QoS yang memburuk bukanlah "
        "kehilangan frame yang dilaporkan penghitung VLC, melainkan waktu putar yang berhenti (stall), "
        "berkurangnya byte yang mencapai demux serta jumlah frame yang ditampilkan selama 15 detik. Nilai "
        "input bytes read 0 KiB dan input bitrate 0 kb/s pada statistik VLC juga bukan throughput jaringan; "
        "keduanya merupakan penghitung input yang tidak relevan pada mode pemutaran ini sehingga throughput "
        "harus dibaca dari benchmark HTTP."
    )


def build_section_7() -> None:
    h1(7, "Analisis QoS dan Perilaku ABR")
    h2("7.1 Perbandingan QoS Normal dan Terbatas")
    qos_rows = [
        ["Latency RTT ping ke 1.1.1.1",
         f"{fnum(PING['rata_ms'], 3)} ms (min {fnum(PING['min_ms'], 3)}; maks {fnum(PING['max_ms'], 3)})",
         "Tidak diukur terpisah",
         "Jalur internet eksternal; bukan jalur lokal server HLS"],
        ["Latency respons HTTP HLS (TTFB)",
         f"{fnum(BN['ttfb_rata_ms'], 3)} ms",
         f"{fnum(BT['ttfb_rata_ms'], 3)} ms",
         "Hanya header respons pada loopback lokal"],
        ["Throughput unduh 360p",
         f"{fnum(BN['throughput_agregat_360p_mbps'], 4)} Mbps",
         f"{fnum(BT['throughput_agregat_360p_mbps'], 4)} Mbps",
         "10 segmen berurutan; batas throttle 1 Mbps per respons"],
        ["Bitrate konten varian yang diputar",
         "720p: rata-rata 2,3909 Mbps; puncak 3,9197 Mbps",
         "720p: rata-rata 2,3909 Mbps; puncak 3,9197 Mbps",
         "Kedua kondisi memilih 720p berdasarkan log decoder/permintaan"],
        ["Jitter RTT ping",
         f"{fnum(PING['jitter_estimasi_ms'], 3)} ms",
         "Tidak diukur terpisah",
         "Estimasi rata-rata |RTTᵢ − RTTᵢ₋₁|"],
        ["Jitter TTFB permintaan HLS",
         f"{fnum(BN['jitter_ttfb_ms'], 3)} ms",
         f"{fnum(BT['jitter_ttfb_ms'], 3)} ms",
         "Variasi waktu tanggap header; bukan jitter paket"],
        ["Buffering/stall",
         "0 detik; lag akhir 1,57 detik",
         "Total 6,23 detik; stall utama 5,73 detik rata-rata; lag akhir 8,23 detik",
         "Plateau get_time ≥ 1,5 detik pada 0,5 detik sampling"],
        ["Packet/frame/buffer loss",
         "Ping loss 0%; frames lost 0; audio lost 0",
         "Ping tidak diukur; frames lost 0–1 (rata-rata 0,33); audio lost 0",
         "Dampak utama kondisi terbatas berupa stall, bukan loss"],
        ["Demux bitrate internal VLC",
         f"{fnum(VN['demux_kbps'], 2)} kb/s",
         f"{fnum(VT['demux_kbps'], 2)} kb/s",
         "Indikator internal VLC, bukan throughput jaringan"],
    ]
    add_table(
        ["Parameter QoS", "Normal", "Terbatas", "Sumber/Catatan"],
        qos_rows,
        [3.9, 3.65, 3.75, 4.7],
        caption="Tabel perbandingan parameter QoS kondisi normal dan bandwidth terbatas.",
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        note="Sumber: hasil/tabel_qos.csv, hasil/ping_normal.json, hasil/benchmark_ringkasan.json, dan hasil/vlc_ringkasan.json.",
        size=8.4,
        first_col_bold=True,
    )
    body(
        "Tabel 5 menunjukkan bahwa kinerja jaringan dan kualitas pemutaran tidak bergerak dengan arah yang "
        "sama. Pada kondisi terbatas, throughput 360p masih 1,0077 Mbps dan total unduhan 10 segmen hanya "
        "86,18% dari durasi medianya, tetapi pengalaman pemutaran VLC jauh menurun: frames displayed tinggal "
        "62,7%, demux bytes tinggal 31,8%, lag akhir naik dari 1,57 menjadi 8,23 detik, dan muncul stall "
        "total 6,23 detik. Angka throughput agregat yang tampak memadai menyembunyikan masalah pada level "
        "segmen, pilihan varian, dan buffer."
    )
    body(
        "Hal ini menegaskan perbedaan antara QoS jaringan dan Quality of Experience (QoE) pengguna. Throughput, "
        "latency, dan loss adalah parameter jaringan; QoE streaming juga dipengaruhi oleh waktu mulai putar, "
        "jumlah dan durasi rebuffering, resolusi yang benar-benar tampil, serta kestabilan bitrate. QoS yang "
        "dinilai hanya dari satu metrik dapat memberi kesimpulan yang menyesatkan."
    )

    h2("7.2 Mengapa ABR Memilih 720p pada Kondisi Terbatas")
    body(
        "VLC memulai pemutaran dengan varian 360p. Setelah segmen 360p pertama selesai diunduh, log server "
        "mencatat permintaan playlist dan segmen 720p pada detik ke-7, tanpa permintaan 480p. Keputusan ini "
        "tidak konsisten dengan anggapan bahwa pemutar akan memilih varian paling rendah atau naik bertahap "
        "saat throughput hanya sekitar 1 Mbps; kenyataannya VLC 3.0.24 pada lingkungan headless ini langsung "
        "melompat ke 720p. Penyebab internal pasti bergantung pada modul adaptif dan cara VLC mengestimasi "
        "throughput, tetapi konsekuensinya dapat diukur secara objektif."
    )
    body(
        f"Varian 720p membutuhkan rata-rata 2,3909 Mbps dan puncak 3,9197 Mbps, jauh melebihi batas 1 Mbps. "
        f"Segmen 720p seg_001 memerlukan {fnum(S720_T['total_ms'] / 1000, 3)} detik untuk diunduh padahal "
        f"durasi medianya 4,171 detik (rasio {fnum(S720_T['rasio_unduh_media'], 4)}). Segmen tersebut tidak "
        "mungkin diputar real-time; setelah buffer awal habis, get_time VLC berhenti pada detik ke-7 atau ke-8 "
        "selama sekitar 6 detik. Selama jendela 15 detik, VLC belum menurunkan pilihannya. Sebagai pembanding, "
        "kondisi normal memilih 720p yang sama tetapi mendownload segmen tersebut dalam "
        f"{fnum(S720_N['total_ms'] / 1000, 3)} detik sehingga tidak terjadi stall."
    )
    callout(
        "Akar masalah:",
        "Pilihan ABR tidak dapat dibenarkan hanya dari rata-rata throughput. Varian 720p membutuhkan "
        "throughput yang jauh di atas 1 Mbps; pada batas 1 Mbps bahkan 360p memiliki puncak 1,37 Mbps dan "
        "rasio segmen terburuk 1,356, sehingga buffer tetap diperlukan. Server throttle juga membatasi per "
        "respons, bukan agregat, sehingga pengujian ini belum merepresentasikan jaringan 1 Mbps yang ketat.",
        fill="FFF5E8", border_color="D08B2E",
    )

    h2("7.3 Faktor Penyebab dan Implikasi")
    bullet("**Ketidakcukupan headroom varian terendah.** Rata-rata 360p 868,5 kbps sudah memakai 86,9% dari "
           "batas 1 Mbps dan puncaknya 1.369,9 kbps. Pada jaringan 1 Mbps yang ketat, varian ini tidak memiliki "
           "ruang aman untuk burst segmen.")
    bullet("**BANDWIDTH master lebih rendah daripada puncak aktual.** Nilai 1/1,6/2,8 Mbps berada di atas "
           "rata-rata, tetapi 37–43% di bawah puncak segmen. Master playlist memberi gambaran kebutuhan "
           "bandwidth yang terlalu optimistis.")
    bullet("**Segmen panjang dan tidak seragam.** Empat segmen berdurasi 8,342 detik. Semakin panjang segmen, "
           "semakin lama pemutar menunggu data baru sebelum dapat bereaksi; perubahan bitrate juga tertunda.")
    bullet("**Kebijakan ABR terlalu agresif.** VLC melompat 360p → 720p dan melewati 480p. Pada batas 1 Mbps, "
           "keputusan ini tidak mempertimbangkan buffer/throughput secara konservatif.")
    bullet("**Model throttle tidak agregat.** Setiap koneksi mendapat jatah 1 Mbps sendiri. Pemutar yang membuka "
           "beberapa koneksi dapat memperoleh total throughput lebih dari 1 Mbps, sehingga hasil uji belum "
           "setara dengan jaringan yang dibatasi pada antarmuka atau router.")
    body(
        "Implikasi praktisnya, peningkatan QoS streaming tidak cukup dilakukan dengan menaikkan bandwidth atau "
        "menambah varian. Perlu kombinasi segmentasi yang lebih pendek, tangga bitrate dengan puncak yang "
        "terkendali, master playlist yang jujur, serta logika ABR yang mempertimbangkan buffer dan throughput "
        "terukur secara konservatif."
    )

    h2("7.4 Keterbatasan Pengukuran")
    bullet("Pengujian hanya memakai satu host melalui loopback; tidak ada emulasi packet loss, delay, atau "
           "jitter jaringan pada jalur HLS. Ping eksternal dan jalur HLS lokal tidak melewati jalur yang sama.")
    bullet("Throttle membatasi tiap respons HTTP, bukan total bandwidth semua koneksi. Pembatasan dilakukan di "
           "level aplikasi Python, bukan queue jaringan.")
    bullet("Pemutaran VLC dilakukan headless dengan vout/aout dummy. Statistik diambil melalui remote control; "
           "tidak ada tangkapan layar GUI, dan penghitung frame/demux dapat dipengaruhi lingkungan Termux/Android.")
    bullet("Jendela pengukuran 15 detik dan tiga pengulangan cukup untuk memperlihatkan stall, tetapi belum "
           "mencakup siklus ABR jangka panjang maupun perilaku setelah 20–30 detik.")
    bullet("Ping kondisi terbatas tidak dilakukan karena throttle tidak memengaruhi jalur ICMP; sebagai gantinya "
           "dipakai TTFB HLS yang hanya mengukur header respons.")
    bullet("Data modul berisi contoh angka yang berbeda dari berkas HLS aktual di repositori; laporan ini "
           "memakai hasil pengukuran ulang terhadap berkas aktual.")


def build_section_8() -> None:
    h1(8, "Rekomendasi Konfigurasi Streaming")
    body(
        "Rekomendasi berikut disusun berdasarkan temuan terukur: segmen maksimum 8,34 detik, puncak bitrate "
        "melebihi BANDWIDTH master, varian 360p belum aman pada batas 1 Mbps, dan ABR VLC melompat langsung "
        "dari 360p ke 720p. Rekomendasi dibagi menjadi segmentasi, tangga bitrate, mekanisme ABR, dan metode uji."
    )

    h2("8.1 Durasi Segmen 4–6 Detik")
    add_figure(
        "grafik_durasi_segmen.png",
        "Durasi sepuluh segmen HLS; empat segmen berada di atas 6 detik dan seluruh varian memakai pola durasi yang sama.",
    )
    body(
        "Durasi segmen sebaiknya diseragamkan dalam rentang 4–6 detik dengan keyframe yang dipaksa pada batas "
        "segmen. Segmen 8,342 detik memperbesar waktu tunggu satu siklus ABR dan membuat respons terhadap "
        "perubahan bandwidth lebih lambat. Segmen yang terlalu pendek (<4 detik) juga tidak disarankan karena "
        "menambah jumlah request dan overhead HTTP. Untuk konten ini, target 4 detik atau 6 detik harus "
        "diverifikasi dari nilai EXTINF di playlist setelah encoding."
    )
    add_code(
        "# Contoh potongan parameter encoder HLS (sesuaikan codec/bitrate)\n"
        "ffmpeg -i input.mp4 -c:v libx264 -preset veryfast -g 120 -keyint_min 120 \\\n"
        "  -sc_threshold 0 -force_key_frames \"expr:gte(t,n_forced*4)\" \\\n"
        "  -hls_time 4 -hls_list_size 0 -hls_playlist_type vod \\\n"
        "  -hls_segment_filename \"seg_%03d.ts\" playlist.m3u8"
    )
    body(
        "Setelah encoding, periksa bahwa semua EXTINF berada pada 4–6 detik (toleransi kecil) dan "
        "EXT-X-TARGETDURATION disesuaikan dengan durasi segmen terpanjang. Segmen yang lebih pendek membuat "
        "pemutar lebih cepat mengumpulkan sampel throughput dan lebih cepat bereaksi terhadap penurunan kualitas."
    )

    h2("8.2 Jumlah Varian, Tangga Bitrate, dan BANDWIDTH Master")
    body(
        "Tiga varian sudah cukup untuk pengujian dasar, tetapi tangga bitrate perlu memperhitungkan puncak, "
        "bukan hanya rata-rata. Jika berkas saat ini dipertahankan tanpa encode ulang, nilai BANDWIDTH master "
        "yang lebih jujur adalah sekitar 1,5; 2,5; dan 4,3 Mbps (puncak terukur ditambah margin ±10%). Namun "
        "memperbaiki master saja tidak cukup: pada jaringan 1 Mbps, puncak 360p 1,37 Mbps tetap melampaui batas. "
        "Karena itu perlu penambahan varian terendah (misalnya 240p) atau penurunan target bitrate 360p beserta "
        "pembatasan puncak encoder."
    )
    body(
        "Tabel 6 memberikan contoh target tangga bitrate untuk lingkungan 1 Mbps. Angka tersebut adalah "
        "target re-encode, bukan hasil encode ulang yang sudah terukur. Puncak total mencakup video, audio, "
        "dan perkiraan overhead kontainer; nilai BANDWIDTH master disarankan sedikit di atas puncak total "
        "tersebut, bukan di bawah rata-rata."
    )
    add_table(
        ["Varian", "Resolusi", "Target video", "Audio", "Target puncak total", "BANDWIDTH disarankan"],
        [
            ["240p", "426×240", "250–300 kbps", "64 kbps", "≤ 450 kbps", "550.000 bps"],
            ["360p", "640×360", "480–560 kbps", "96 kbps", "≤ 750 kbps", "900.000 bps"],
            ["480p", "854×480", "1,0–1,2 Mbps", "128 kbps", "≤ 1,45 Mbps", "1.600.000 bps"],
            ["720p", "1280×720", "1,9–2,2 Mbps", "128 kbps", "≤ 2,55 Mbps", "2.800.000 bps"],
        ],
        [1.55, 1.9, 2.55, 1.85, 2.9, 3.25],
        caption="Contoh target tangga bitrate dan BANDWIDTH untuk lingkungan jaringan 1 Mbps.",
        aligns=[WD_ALIGN_PARAGRAPH.CENTER] * 6,
        note="Target puncak total adalah perkiraan termasuk overhead; verifikasi dengan mengukur ukuran segmen aktual. BANDWIDTH master diisi puncak total terukur ditambah margin.",
        size=8.7,
        first_col_bold=True,
    )
    body(
        "Pembatasan puncak dapat dilakukan pada encoder menggunakan mode constrained bitrate, misalnya "
        "kombinasi -b:v, -maxrate, dan -bufsize. Untuk 360p, target video 480–560 kbps dengan -maxrate 560k "
        "dan -bufsize sekitar dua kali maxrate, ditambah audio 96 kbps, akan menghasilkan puncak total jauh "
        "di bawah 1 Mbps. Setelah itu, ukur ulang maximal segment bitrate dan perbarui master.m3u8."
    )

    h2("8.3 Mekanisme ABR yang Lebih Konservatif")
    bullet("**Mulai dari varian rendah atau batasi estimasi awal.** Jangan langsung menaikkan varian sebelum "
           "pemutar memiliki minimal dua segmen terukur dan buffer mencukupi.")
    bullet("**Gunakan throughput rata-rata bergerak dan buffer.** Estimasi throughput sebaiknya dihitung dari "
           "2–3 segmen terakhir dan dikombinasikan dengan level buffer. Faktor keamanan 0,7–0,8 dari estimasi "
           "throughput lazim dipakai sebelum menaikkan bitrate.")
    bullet("**Naik bertahap antar-varian.** Dari 360p naik ke 480p terlebih dahulu, lalu ke 720p hanya jika "
           "throughput beberapa segmen berturut-turut mencukupi. Lompatan 360p → 720p tanpa 480p seperti yang "
           "teramati pada VLC perlu dihindari.")
    bullet("**Turun lebih cepat daripada naik.** Jika rasio waktu unduh segmen melewati 1 atau buffer turun di "
           "bawah ambang aman, turunkan varian sebelum stall terjadi. Pada batas 1 Mbps, batas atas praktis "
           "adalah 360p dengan encoder yang sudah dibatasi puncaknya, bukan 720p.")
    bullet("**Pilih profil ABR yang sesuai perangkat.** VLC memiliki modul adaptif sendiri; perilaku di "
           "lingkungan headless dapat berbeda dari desktop. Bandingkan beberapa konfigurasi pemutar atau "
           "lakukan verifikasi dengan pemutar HLS yang mendukung pengaturan buffer/throughput sebelum "
           "menetapkan kebijakan produksi.")

    h2("8.4 Pengujian Ulang dengan Pembatasan Agregat")
    body(
        "Agar rekomendasi tervalidasi, pengujian perlu diulang dengan pembatasan bandwidth agregat, misalnya "
        "melalui queue token bucket bersama, tc/netem pada antarmuka atau router, atau network emulator. "
        "Selain itu, durasi pengamatan sebaiknya lebih panjang (minimal 60 detik atau beberapa siklus segmen), "
        "dengan 3–5 pengulangan per kondisi. Rekam log permintaan HTTP, statistik pemutar, throughput per "
        "segmen, waktu stall, serta tangkapan paket bila memungkinkan."
    )
    bullet("Bandingkan kondisi bandwidth 0,75; 1; 2; dan 5 Mbps untuk melihat titik ketika 360p, 480p, dan 720p "
           "mulai dapat diputar tanpa stall.")
    bullet("Catat waktu perpindahan varian, jumlah rebuffer, lama stall, dan resolusi yang ditampilkan; jangan "
           "hanya mengandalkan throughput rata-rata.")
    bullet("Uji juga sensitivitas terhadap latency dan packet loss. Bila perangkat GUI tersedia, simpan "
           "tangkapan layar statistik VLC dan panel Codec Information sebagai bukti tambahan.")

    h2("8.5 Matriks Rekomendasi")
    add_table(
        ["Temuan", "Bukti Terukur", "Rekomendasi", "Prioritas"],
        [
            ["Segmen terlalu panjang", "4 dari 10 segmen berdurasi 8,342 s; target 4–6 s",
             "Seragamkan segmen 4–6 s dan paksa keyframe pada batas segmen", "Tinggi"],
            ["BANDWIDTH master di bawah puncak", "Puncak 1.369,9; 2.295,9; 3.919,7 kbps vs master 1; 1,6; 2,8 Mbps",
             "Hitung ulang BANDWIDTH dari puncak terukur atau batasi puncak encoder", "Tinggi"],
            ["360p belum aman di batas 1 Mbps", "Puncak 360p 1.369,9 kbps; rasio terburuk 1,356",
             "Tambah varian 240p atau batasi puncak 360p (target total ≤ 750 kbps)", "Tinggi"],
            ["ABR melompat ke 720p", "480p tidak diminta; 720p diminta detik ke-7; stall rata-rata 6,23 s",
             "Gunakan estimasi throughput+buffer, naik bertahap, turun sebelum stall", "Tinggi"],
            ["Throttle tidak agregat", "Batas berlaku per respons; VLC dapat membuka beberapa koneksi",
             "Uji dengan pembatas bandwidth agregat atau network emulator", "Sedang"],
            ["Cakrawala uji pendek dan headless", "3×15 detik; ping terbatas tidak diukur; tanpa screenshot GUI",
             "Perpanjang pengamatan, tambah kondisi, rekam packet trace, lengkapi bukti GUI bila tersedia", "Sedang"],
        ],
        [3.7, 4.4, 5.8, 2.1],
        caption="Matriks temuan, bukti, dan rekomendasi perbaikan.",
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER],
        size=8.4,
        first_col_bold=True,
    )


def build_section_9() -> None:
    h1(9, "Penyelesaian Tugas dan Latihan")
    body(
        "Tugas pada modul Pertemuan 12 terdiri atas tiga bagian: perbandingan QoS kondisi normal dan "
        "terbatas, analisis perilaku ABR, serta penyusunan rekomendasi konfigurasi. Tabel 8 memetakan "
        "setiap tugas ke bukti yang disertakan dalam laporan dan berkas hasil."
    )
    add_table(
        ["No", "Tugas Modul", "Bukti yang Disertakan", "Lokasi"],
        [
            ["1", "Tabel QoS normal vs bandwidth terbatas (latency, bitrate, jitter, buffering) beserta "
             "bukti pengukuran ping, statistik VLC, dan codec.",
             "Tabel 5; Gambar 3, 4, dan 5; tabel benchmark; statistik VLC; data mentah JSON/CSV dan log RC. "
             "Karena VLC dijalankan headless, tidak ada tangkapan layar GUI; sebagai gantinya disertakan "
             "log remote control asli dan grafik dari data terekam.",
             "Subbab 6.2–6.4 dan 7.1; hasil/ping_normal.json; hasil/tabel_qos.csv; hasil/vlc_*_runs.json; hasil/log/"],
            ["2", "Analisis perilaku ABR berdasarkan data pengamatan: mulai dari varian apa, beralih ke "
             "varian mana, dan bagaimana perubahan resolusinya.",
             "Tabel 4; Gambar 5; log decoder (Reinit context 640×368 → 1280×720) dan log permintaan server "
             "yang menunjukkan 480p tidak pernah diminta serta 720p diminta pada detik ke-7 di kondisi terbatas.",
             "Subbab 6.4 dan 7.2; hasil/vlc_normal_runs.json; hasil/vlc_terbatas_runs.json; hasil/log/vlc_*.log"],
            ["3", "Rekomendasi konfigurasi streaming agar kualitas tetap stabil pada bandwidth berubah, "
             "termasuk durasi segmen, jumlah/bitrate varian, dan logika ABR.",
             "Tabel 6 dan 7; rekomendasi segmentasi 4–6 detik, BANDWIDTH berbasis puncak, tangga bitrate "
             "dengan batas puncak, logika ABR throughput+buffer, dan usulan pengujian ulang.",
             "Bab 8; hasil/grafik_durasi_segmen.png; hasil/analisis_hls.csv"],
        ],
        [0.8, 4.2, 6.8, 4.2],
        caption="Pemetaan tugas praktikum terhadap bukti dan lokasi berkas.",
        aligns=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        size=8.3,
    )
    body(
        "Modul meminta tangkapan layar statistik VLC dan panel Codec Information. Lingkungan praktikum ini "
        "menjalankan VLC tanpa jendela GUI dengan vout dan aout dummy, sehingga bukti yang sah yang dapat "
        "dikumpulkan adalah statistik VLC yang direkam melalui remote control, log permintaan server, tabel, "
        "JSON/CSV, dan grafik. Tidak ada screenshot GUI yang dibuat atau direkayasa. Untuk melengkapi bukti "
        "visual saat mengerjakan di desktop, langkah manual pada Subbab 5.2 dapat diulang di VLC berjendela, "
        "lalu panel Tools > Media Information (Statistics dan Codec) diambil tangkapan layarnya."
    )


def build_section_10() -> None:
    h1(10, "Kesimpulan")
    above = [100 * (h["bitrate_puncak_kbps"] / (h["bandwidth_master_bps"] / 1000) - 1) for h in (H360, H480, H720)]
    numbered([
        f"Karakteristik paket HLS aktual berbeda dari sekadar angka pada master playlist. Bitrate rata-rata "
        f"360p, 480p, dan 720p adalah {fnum(H360['bitrate_rata_kbps'], 1)}, {fnum(H480['bitrate_rata_kbps'], 1)}, "
        f"dan {fnum(H720['bitrate_rata_kbps'], 1)} kbps, sedangkan puncaknya {fnum(H360['bitrate_puncak_kbps'], 1)}, "
        f"{fnum(H480['bitrate_puncak_kbps'], 1)}, dan {fnum(H720['bitrate_puncak_kbps'], 1)} kbps. Nilai BANDWIDTH "
        f"master (1; 1,6; 2,8 Mbps) berada di atas rata-rata tetapi {fnum(min(above), 1)}–{fnum(max(above), 1)}% "
        "di bawah puncak segmen, dan durasi segmen mencapai 8,342 detik.",
        f"Pada jalur eksternal kondisi normal, ping 20 paket tanpa loss memberikan RTT rata-rata "
        f"{fnum(PING['rata_ms'], 3)} ms (min {fnum(PING['min_ms'], 3)} ms; maks {fnum(PING['max_ms'], 3)} ms) "
        f"dan estimasi jitter {fnum(PING['jitter_estimasi_ms'], 3)} ms. Benchmark loopback normal mencapai "
        f"{fnum(BN['throughput_agregat_360p_mbps'], 4)} Mbps, sedangkan throttle menghasilkan "
        f"{fnum(BT['throughput_agregat_360p_mbps'], 4)} Mbps untuk 10 segmen 360p.",
        f"Pembatasan 1 Mbps per respons menurunkan QoS pemutaran secara nyata. Rata-rata tiga run VLC menunjukkan "
        f"demux {fnum(VN['demux_kib'], 2)} KiB menjadi {fnum(VT['demux_kib'], 2)} KiB, frames displayed "
        f"{fnum(VN['frames_displayed'], 2)} menjadi {fnum(VT['frames_displayed'], 2)}, lag akhir "
        f"{fnum(VN['lag_akhir_s'], 2)} menjadi {fnum(VT['lag_akhir_s'], 2)} detik, dan stall total dari 0 "
        f"menjadi {fnum(VT['total_durasi_stall_s'], 2)} detik. Sebaliknya frames lost tetap rendah "
        f"(rata-rata {fnum(VT['frames_lost'], 2)}), sehingga stall—bukan loss—merupakan gejala utama.",
        "ABR VLC 3.0.24 pada kedua kondisi memilih 360p lalu langsung 720p dan melewati 480p. Pada kondisi "
        "terbatas, permintaan 720p muncul pada detik ke-7, lalu segmen 720p yang hanya berdurasi media 4,171 "
        "detik memerlukan 16,296 detik untuk diunduh (rasio 3,9071). Keputusan ini tidak layak untuk batas "
        "1 Mbps dan berujung pada stall rata-rata 6,23 detik.",
        "Rekomendasi utama adalah menyeragamkan segmen pada 4–6 detik, membatasi puncak bitrate encoder, "
        "mengisi BANDWIDTH master berdasarkan puncak terukur, menambah varian rendah atau menurunkan target "
        "360p, serta menggunakan ABR yang mempertimbangkan throughput dan buffer secara konservatif. Pengujian "
        "lanjutan perlu memakai pembatas bandwidth agregat, durasi pengamatan lebih panjang, dan bukti GUI "
        "apabila lingkungan desktop tersedia.",
    ])


def build_section_11() -> None:
    h1(11, "Lampiran")
    h2("A. Daftar Berkas Hasil")
    bullet("hls_input/ — master.m3u8, throttle_server.py, serta hls_360p/, hls_480p/, hls_720p/ berisi playlist dan 10 segmen per varian.")
    bullet("praktikum_12.py, buat_grafik.py, buat_laporan.py — otomasi pengukuran, pembuatan grafik, dan pembuatan laporan.")
    bullet("hasil/analisis_hls.json dan .csv — karakteristik tiap varian, segmen, ukuran, bitrate rata-rata, dan puncak.")
    bullet("hasil/ping_normal.json dan ping_rtt.csv — 20 RTT ping beserta ringkasan latency, loss, jitter, dan mdev.")
    bullet("hasil/benchmark_ringkasan.json, benchmark_segmen_normal/terbatas.json/.csv — benchmark 10 segmen 360p dan satu segmen 720p.")
    bullet("hasil/vlc_normal_runs.json, vlc_terbatas_runs.json, vlc_semua_runs.json, vlc_ringkasan.json — statistik dan sampel get_time tiap run.")
    bullet("hasil/tabel_qos.json, tabel_qos.csv — rekap parameter QoS kedua kondisi.")
    bullet("hasil/grafik_*.png — enam gambar yang ditampilkan dalam laporan.")
    bullet("hasil/log/ — log server HTTP dan log VLC untuk tiap run, benchmark, dan pelacakan permintaan.")

    h2("B. Perintah Reproduksi")
    add_code(
        "cd Pertemuan_12\n"
        "python praktikum_12.py     # pengukuran lengkap (sekitar 3 menit)\n"
        "python buat_grafik.py      # membuat enam PNG dari hasil/\n"
        "python buat_laporan.py     # membuat Laporan_Pertemuan_12_QoS_ABR.docx"
    )

    h2("C. Master Playlist yang Diuji")
    add_code((HLS_DIR / "master.m3u8").read_text(encoding="utf-8").strip())

    h2("D. Cuplikan Lengkap Handler Throttle")
    add_code(
        "class ThrottleHandler(SimpleHTTPRequestHandler):\n"
        "    def copyfile(self, source, outputfile):\n"
        "        while True:\n"
        "            start_time = time.monotonic()\n"
        "            chunk = source.read(CHUNK_SIZE)\n"
        "            if not chunk:\n"
        "                break\n"
        "            outputfile.write(chunk)\n"
        "            outputfile.flush()\n"
        "            elapsed = time.monotonic() - start_time\n"
        "            expected_time = len(chunk) / LIMIT_BYTES_PER_SECOND\n"
        "            delay = expected_time - elapsed\n"
        "            if delay > 0:\n"
        "                time.sleep(delay)"
    )

    h2("E. Rincian Tiga Run Pemutaran VLC")
    raw_rows = []
    for idx in range(3):
        rn = RUNS_NORMAL[idx]
        rt = RUNS_TERBATAS[idx]
        raw_rows.append([
            str(idx + 1),
            fnum(rn["statistik_vlc"].get("demux_kib"), 0),
            fnum(rn["lag_akhir_s"], 3),
            fnum(rn["total_durasi_stall_s"], 3),
            fnum(rt["statistik_vlc"].get("demux_kib"), 0),
            fnum(rt["lag_akhir_s"], 3),
            fnum(rt["total_durasi_stall_s"], 3),
            fnum(rt["stall_terlama_s"], 3),
        ])
    add_table(
        ["Run", "Normal: demux (KiB)", "Normal: lag (s)", "Normal: stall (s)",
         "Terbatas: demux (KiB)", "Terbatas: lag (s)", "Terbatas: stall total (s)",
         "Terbatas: stall utama (s)"],
        raw_rows,
        [1.05, 2.15, 1.75, 1.7, 2.1, 1.85, 2.35, 2.5],
        caption="Data per run pemutaran VLC selama 15 detik.",
        aligns=[WD_ALIGN_PARAGRAPH.CENTER] * 8,
        note="Sumber: hasil/vlc_normal_runs.json dan hasil/vlc_terbatas_runs.json. Run 3 kondisi terbatas memiliki plateau tambahan 1,5 detik sebelum stall utama 5,065 detik.",
        size=8.2,
    )
    body(
        "Semua run normal dan terbatas mencatat resolusi 360p lalu 720p, varian 360p lalu 720p, dan tidak "
        "pernah meminta 480p. Satu-satunya frames lost > 0 terjadi pada run 3 kondisi terbatas (1 frame), "
        "sedangkan audio buffers lost 0 pada seluruh run."
    )


def main() -> None:
    configure_page()
    configure_styles()
    build_cover()
    build_toc()
    build_section_1()
    build_section_2()
    build_section_3()
    build_section_4()
    build_section_5()
    build_section_6()
    build_section_7()
    build_section_8()
    build_section_9()
    build_section_10()
    build_section_11()

    props = doc.core_properties
    props.title = "Laporan Praktikum Sistem Multimedia Pertemuan 12 - Analisis QoS dan ABR Streaming"
    props.subject = "Praktikum Sistem Multimedia"
    props.author = "Praktikum Sistem Multimedia"
    props.keywords = "QoS, HLS, ABR, VLC, streaming, Praktikum 12"
    props.comments = "Dihasilkan otomatis dari hasil pengukuran di folder hasil/."

    doc.save(OUTPUT)
    print(f"Dibuat: {OUTPUT.name} ({OUTPUT.stat().st_size / 1024:.1f} KiB)")
    print(f"Jumlah tabel: {TABLE_NO}, gambar: {FIGURE_NO}")


if __name__ == "__main__":
    main()
