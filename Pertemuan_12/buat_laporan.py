#!/usr/bin/env python3
"""Membuat Laporan_Pertemuan_12_QoS_ABR.docx dengan gaya template PDF.

Gaya mengikuti template Laporan Praktikum Sistem Multimedia:
- A4, margin 2,5 cm, Times New Roman 12 pt, teks hitam.
- Halaman judul dengan logo ITG dan identitas mahasiswa.
- Bagian: Tujuan Praktikum, Alat dan Bahan, Langkah Kerja,
  Hasil dan Analisis, Pembahasan Pertanyaan Analisis, dan Kesimpulan.
- Caption Gambar/Tabel/Keluaran bernomor, tabel grid hitam-putih.
- Nomor halaman di tengah bawah mulai halaman 2.

Jalankan setelah praktikum_12.py dan buat_grafik.py:

    python buat_laporan.py

Data dibaca dari folder hasil/ sehingga angka laporan mengikuti hasil
pengukuran terakhir. Hanya membutuhkan python-docx.
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parent
HASIL = BASE / "hasil"
HLS_DIR = BASE / "hls_input"
LOGO = BASE / "logo_itg.jpg"
OUTPUT = BASE / "Laporan_Pertemuan_12_QoS_ABR.docx"

FONT = "Times New Roman"
BLACK = RGBColor(0, 0, 0)
CONTENT_WIDTH_CM = 16.0

doc = Document()
TABLE_NO = 0
FIGURE_NO = 0
OUTPUT_NO = 0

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
TRPR_ORDER = (
    "cnfStyle", "divId", "gridBefore", "gridAfter", "wBefore", "wAfter", "cantSplit",
    "trHeight", "tblHeader", "tblCellSpacing", "jc", "hidden", "ins", "del", "trPrChange",
)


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

ABOVE_MASTER = [
    100 * (h["bitrate_puncak_kbps"] / (h["bandwidth_master_bps"] / 1000) - 1)
    for h in (H360, H480, H720)
]
BELOW_MASTER = [
    100 * (1 - h["bitrate_rata_kbps"] / (h["bandwidth_master_bps"] / 1000))
    for h in (H360, H480, H720)
]


# ---------------------------------------------------------------------------
# Utilitas dokumen
# ---------------------------------------------------------------------------

def insert_ordered(parent, child, order: tuple[str, ...]) -> None:
    local = child.tag.rsplit("}", 1)[-1]
    rank = order.index(local) if local in order else 999
    for index, existing in enumerate(list(parent)):
        existing_local = existing.tag.rsplit("}", 1)[-1]
        existing_rank = order.index(existing_local) if existing_local in order else 999
        if existing_rank > rank:
            parent.insert(index, child)
            return
    parent.append(child)


def set_run_font(run, name: str = FONT, size: float | None = None,
                 bold: bool | None = None, italic: bool | None = None,
                 color: RGBColor = BLACK) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)
    if size is not None:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_rich(paragraph, text: str, size: float = 12, bold: bool = False,
             italic: bool = False) -> None:
    """Tambahkan teks; **teks** menjadi bold inline."""
    parts = str(text).split("**")
    for index, part in enumerate(parts):
        if not part:
            continue
        run = paragraph.add_run(part)
        set_run_font(run, size=size, bold=bold or (index % 2 == 1), italic=italic)


def style_font(style, size: float, bold: bool = False, italic: bool = False) -> None:
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = BLACK
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), FONT)
    # Hilangkan warna tema bawaan Word agar benar-benar hitam.
    for color in rpr.findall(qn("w:color")):
        rpr.remove(color)


def add_page_field(paragraph) -> None:
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), " PAGE ")
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rfonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), FONT)
    rpr.append(rfonts)
    size = OxmlElement("w:sz")
    size.set(qn("w:val"), "24")
    rpr.append(size)
    size_cs = OxmlElement("w:szCs")
    size_cs.set(qn("w:val"), "24")
    rpr.append(size_cs)
    run.append(rpr)
    text = OxmlElement("w:t")
    text.text = "2"
    run.append(text)
    fld.append(run)
    paragraph._p.append(fld)


def configure_document() -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.8)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.header_distance = Cm(1.25)
    section.footer_distance = Cm(1.11)
    section.different_first_page_header_footer = True

    # Header tidak dipakai, sama seperti template.
    section.header.paragraphs[0].text = ""

    footer = section.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(0)
    fp.paragraph_format.space_after = Pt(0)
    fp.paragraph_format.line_spacing = Pt(14.4)
    add_page_field(fp)

    styles = doc.styles
    normal = styles["Normal"]
    style_font(normal, 12)
    pf = normal.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.space_before = Pt(0)
    pf.space_after = Pt(7)
    pf.line_spacing = Pt(15.8)
    pf.widow_control = True

    for name in ("Heading 1", "Heading 2"):
        style = styles[name]
        style_font(style, 12, bold=True)
        pf = style.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(7)
        pf.space_after = Pt(7)
        pf.line_spacing = Pt(15.8)
        pf.keep_with_next = True
        pf.keep_together = True

    # Daftar bullet/number tidak memakai style bawaan Word.
    for name in ("List Bullet", "List Number"):
        try:
            style = styles[name]
            style_font(style, 12)
        except KeyError:
            pass


def heading1(text: str):
    p = doc.add_paragraph(style="Heading 1")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.line_spacing = Pt(15.8)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, size=12, bold=True)
    return p


def heading2(text: str) -> None:
    p = doc.add_paragraph(style="Heading 2")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.line_spacing = Pt(15.8)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, size=12, bold=True)


def body(text: str, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after: float = 7) -> None:
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = Pt(15.8)
    add_rich(p, text)


def bullet(text: str, marker: str = "•", level: int = 0, space_after: float = 2) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    indent_cm = 0.635 + 0.635 * level
    p.paragraph_format.left_indent = Cm(indent_cm)
    p.paragraph_format.first_line_indent = Cm(-0.635)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = Pt(15.8)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(indent_cm))
    add_rich(p, f"{marker}\t{text}", size=12)


def numbered(items: list[str], space_after: float = 7) -> None:
    for index, text in enumerate(items, start=1):
        bullet(text, marker=f"{index}.", space_after=space_after)


def code_block(text: str, after: float = 10, keep_together: bool = True) -> None:
    """Blok perintah/keluaran: Times New Roman 12 pt, tanpa warna latar."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(0)
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = Pt(13.8)
    p.paragraph_format.keep_together = keep_together
    lines = text.strip("\n").splitlines()
    for index, line in enumerate(lines):
        run = p.add_run(line if line else " ")
        set_run_font(run, size=12)
        if index < len(lines) - 1:
            run.add_break()


def caption(text: str, align=WD_ALIGN_PARAGRAPH.CENTER, *,
            space_before: float = 4, space_after: float = 4,
            keep_with_next: bool = False, indent_cm: float = 0) -> None:
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.left_indent = Cm(indent_cm)
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = Pt(15.8)
    p.paragraph_format.keep_with_next = keep_with_next
    run = p.add_run(text)
    set_run_font(run, size=12, italic=True)


def add_figure(filename: str, text: str, width_cm: float = 14.5) -> None:
    global FIGURE_NO
    FIGURE_NO += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(HASIL / filename), width=Cm(width_cm))
    caption(f"Gambar {FIGURE_NO}. {text}", space_before=3, space_after=7)


def add_output(text: str, block: str) -> None:
    global OUTPUT_NO
    OUTPUT_NO += 1
    caption(
        f"Keluaran {OUTPUT_NO}. {text}",
        align=WD_ALIGN_PARAGRAPH.LEFT,
        space_before=7, space_after=3, keep_with_next=True, indent_cm=0.07,
    )
    code_block(block, after=10)


def set_cell_margins(table, top=60, left=90, bottom=60, right=90) -> None:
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


def set_cell_text(cell, value, *, size: float, bold: bool = False,
                  align=WD_ALIGN_PARAGRAPH.CENTER) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = Pt(13.4)
    add_rich(p, "" if value is None else str(value), size=size, bold=bold)


def add_table(caption_text: str, headers: list[str], rows: list[list],
              widths: list[float], *, aligns: list | None = None,
              font_size: float = 10.5) -> None:
    global TABLE_NO
    TABLE_NO += 1
    caption(
        f"Tabel {TABLE_NO}. {caption_text}",
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=7, space_after=4, keep_with_next=True,
    )

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_cell_margins(table)

    header_row = table.rows[0]
    trpr = header_row._tr.get_or_add_trPr()
    trpr.append(OxmlElement("w:cantSplit"))
    trpr.append(OxmlElement("w:tblHeader"))

    if aligns is None:
        aligns = [WD_ALIGN_PARAGRAPH.CENTER] * len(headers)

    for idx, label in enumerate(headers):
        cell = header_row.cells[idx]
        cell.width = Cm(widths[idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_text(cell, label, size=font_size, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    for row in rows:
        cells = table.add_row().cells
        trpr = table.rows[-1]._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))
        for idx, value in enumerate(row):
            cell = cells[idx]
            cell.width = Cm(widths[idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_text(cell, value, size=font_size, align=aligns[idx])

    for idx, width in enumerate(widths):
        table.columns[idx].width = Cm(width)
    tblw = table._tbl.tblPr.find(qn("w:tblW"))
    if tblw is not None:
        tblw.set(qn("w:type"), "dxa")
        tblw.set(qn("w:w"), str(int(sum(widths) * 567)))

    # Jarak setelah tabel sebelum paragraf berikutnya.
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(7)
    spacer.paragraph_format.line_spacing = Pt(1)


# ---------------------------------------------------------------------------
# Halaman judul
# ---------------------------------------------------------------------------

def cover_paragraph(size: float, bold: bool = False, text: str = "", *,
                    before: float = 0, after: float = 0,
                    line: float | None = None) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = Pt(line if line is not None else size * 1.2)
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold)


def build_cover() -> None:
    if not LOGO.exists():
        raise FileNotFoundError(f"Logo tidak ditemukan: {LOGO}")

    cover_paragraph(18, True, "LAPORAN PRAKTIKUM SISTEM MULTIMEDIA",
                    before=53, after=8, line=22)
    cover_paragraph(16, True, "Pertemuan 12", before=0, after=7, line=20)
    cover_paragraph(14, True, "Analisis QoS dan Adaptive Bitrate (ABR) Streaming",
                    before=0, after=22, line=18)
    cover_paragraph(12, False, "Dosen Pengampu : Dewi Tresnawati, S.Pt., M.T.",
                    before=0, after=112, line=15.8)

    logo_p = doc.add_paragraph()
    logo_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    logo_p.paragraph_format.space_before = Pt(0)
    logo_p.paragraph_format.space_after = Pt(74)
    logo_p.paragraph_format.line_spacing = 1.0
    logo_p.add_run().add_picture(str(LOGO), width=Cm(4.2), height=Cm(4.16))

    cover_paragraph(12, False, "Disusun oleh :", before=0, after=8, line=15.8)
    cover_paragraph(12, True, "Fugi Kusnaedi", before=0, after=2, line=14.4)
    cover_paragraph(12, True, "2406088", before=0, after=2, line=14.4)
    cover_paragraph(12, True, "Informatika C", before=0, after=56.5, line=14.4)
    cover_paragraph(12, True, "FAKULTAS ILMU KOMPUTER", before=0, after=0, line=20)
    cover_paragraph(12, True, "PROGRAM STUDI TEKNIK INFORMATIKA", before=0, after=0, line=20)
    cover_paragraph(12, True, "INSTITUT TEKNOLOGI GARUT", before=0, after=0, line=20)
    cover_paragraph(12, True, "2026", before=0, after=0, line=20)


def build_tujuan() -> None:
    p = heading1("Tujuan Praktikum")
    p.paragraph_format.page_break_before = True
    body(
        "Pada praktikum pertemuan kedua belas ini, saya mempelajari Quality of Service "
        "(QoS) pada streaming multimedia dan perilaku Adaptive Bitrate (ABR) ketika "
        "bandwidth jaringan berubah. Saya menggunakan paket HLS hasil pertemuan "
        "sebelumnya yang terdiri atas tiga varian, yaitu 360p, 480p, dan 720p, kemudian "
        "mengukur kualitas pemutaran pada kondisi jaringan normal dan kondisi bandwidth "
        "terbatas 1 Mbps. Saya memahami bahwa QoS tidak hanya ditentukan oleh throughput "
        "jaringan, tetapi juga latency, jitter, packet loss, buffering, dan kestabilan "
        "pemutaran."
    )
    body("Tujuan praktikum yang saya capai adalah:")
    bullet("Mengukur parameter QoS streaming, meliputi latency, throughput/bitrate, "
           "jitter, buffering, serta packet atau frame loss.")
    bullet("Membandingkan QoS pada kondisi jaringan normal dan kondisi bandwidth terbatas "
           "1 Mbps per respons.")
    bullet("Mengamati perilaku ABR, khususnya varian yang diminta dan perubahan resolusi "
           "yang benar-benar terjadi selama pemutaran.")
    bullet("Menjelaskan hubungan antara throughput jaringan, pemilihan bitrate oleh "
           "pemutar, dan kelangsungan pemutaran (rebuffering atau stall).")
    bullet("Menyusun rekomendasi konfigurasi segmentasi, tangga bitrate, master playlist, "
           "dan mekanisme ABR yang lebih sesuai untuk koneksi terbatas.")
    body(
        "Seluruh pengukuran saya jalankan secara terotomasi melalui praktikum_12.py. "
        "VLC dijalankan secara headless tanpa jendela GUI melalui remote control TCP, "
        "sehingga statistik pemutar dapat direkam langsung. Karena tidak ada jendela "
        "VLC, bukti pendukung laporan ini berupa log remote control, log permintaan "
        "server, data JSON/CSV, tabel, dan grafik, bukan tangkapan layar GUI."
    )


def build_alat_bahan() -> None:
    heading1("Alat dan Bahan")
    body("Alat dan bahan yang saya gunakan pada praktikum ini adalah:")
    bullet("Ponsel Android dengan aplikasi Termux sebagai lingkungan terminal Linux.")
    bullet("Python 3.14.10 untuk menjalankan server HTTP lokal (modul http.server), "
           "server throttle, benchmark unduhan, serta pengolahan data JSON dan CSV.")
    bullet("VLC Media Player 3.0.24 melalui perintah cvlc untuk memutar HLS secara "
           "headless dengan output video dan audio dummy.")
    bullet("Paket HLS Pertemuan 11 di folder hls_input/ yang terdiri atas master.m3u8, "
           "tiga media playlist varian, dan 30 segmen MPEG-TS (10 segmen per varian).")
    bullet("Antarmuka loopback 127.0.0.1 untuk kondisi normal, serta throttle_server.py "
           "untuk membatasi kecepatan pengiriman setiap respons HTTP menjadi maksimum "
           "1 Mbps.")
    bullet("Perintah ping ke 1.1.1.1 untuk mengukur latency, packet loss, dan jitter "
           "pada jalur internet eksternal.")
    bullet("Pustaka Pillow untuk membuat enam grafik PNG dan python-docx untuk menyusun "
           "laporan berformat .docx.")


def build_langkah_kerja() -> None:
    heading1("Langkah Kerja")

    heading2("Persiapan Praktikum")
    body(
        "Pertama, saya menyiapkan folder Pertemuan_12 yang berisi hls_input/, "
        "praktikum_12.py, buat_grafik.py, dan buat_laporan.py. Saya menyalin paket HLS "
        "Pertemuan 11 ke folder hls_input/ tanpa mengubah playlist maupun segmennya, lalu "
        "menambahkan throttle_server.py. Karena tidak ada encode ulang, pengukuran "
        "berfokus pada perilaku jaringan dan pemutar terhadap paket HLS yang sudah ada."
    )
    body("Versi perangkat lunak saya periksa melalui terminal dengan perintah berikut.")
    code_block("python3 --version\ncvlc --version")
    body(f"Hasil pemeriksaan menunjukkan Python 3.14.10 dan VLC 3.0.24. Susunan folder "
         "yang saya gunakan ditunjukkan pada gambar berikut.")
    add_figure(
        "grafik_struktur_folder.png",
        "Struktur folder Praktikum Pertemuan 12, termasuk hls_input/, hasil/, dan berkas skrip.",
        width_cm=13.8,
    )

    heading2("Pemeriksaan Paket HLS")
    body(
        "Saya membaca master.m3u8 dan ketiga media playlist untuk mengetahui varian, "
        "urutan segmen, serta durasi tiap segmen. Isi master playlist yang saya uji "
        "adalah sebagai berikut."
    )
    code_block((HLS_DIR / "master.m3u8").read_text(encoding="utf-8").strip())
    body(
        "Di dalam setiap folder varian, saya menemukan media playlist dengan 10 segmen. "
        "Total durasi ketiga varian sama, yaitu 58,193 detik, sedangkan ukuran dan "
        "bitrate meningkat sesuai resolusi. Ringkasan hasil pemeriksaan berkas yang saya "
        "peroleh adalah sebagai berikut."
    )
    add_output(
        "Ringkasan hasil pemeriksaan jumlah segmen, durasi, ukuran, dan bitrate tiap varian.",
        "\n".join([
            "varian  segmen  durasi (s)  ukuran (MiB)  rata-rata (kbps)",
            f"360p    {H360['jumlah_segmen']:<7} {fnum(H360['total_durasi_s'], 3):<12} "
            f"{fnum(H360['total_ukuran_mib'], 3):<13} {fnum(H360['bitrate_rata_kbps'], 1)}",
            f"480p    {H480['jumlah_segmen']:<7} {fnum(H480['total_durasi_s'], 3):<12} "
            f"{fnum(H480['total_ukuran_mib'], 3):<13} {fnum(H480['bitrate_rata_kbps'], 1)}",
            f"720p    {H720['jumlah_segmen']:<7} {fnum(H720['total_durasi_s'], 3):<12} "
            f"{fnum(H720['total_ukuran_mib'], 3):<13} {fnum(H720['bitrate_rata_kbps'], 1)}",
            f"durasi segmen maksimum = {fnum(H360['durasi_segmen_maks_s'], 6)} s "
            "(pola 8,341667 s; 4,170833 s; 3,971956 s)",
        ]),
    )
    body(
        "Saya mencatat bahwa nilai BANDWIDTH pada master playlist adalah 1 Mbps untuk "
        "360p, 1,6 Mbps untuk 480p, dan 2,8 Mbps untuk 720p. Nilai tersebut tidak sama "
        "dengan bitrate rata-rata hasil pengukuran, sehingga perlu diperiksa lebih lanjut "
        "pada bagian hasil dan analisis."
    )

    heading2("Pengukuran QoS Jaringan Normal")
    body(
        "Untuk kondisi normal, saya menjalankan server HTTP dari folder hls_input dengan "
        "perintah berikut."
    )
    code_block("cd hls_input\npython -m http.server 8000")
    body(
        "Pada terminal lain saya menjalankan VLC tanpa jendela melalui remote control. "
        "VLC memakai output video dan audio dummy, lalu daftar putar ditambahkan melalui "
        "perintah add."
    )
    code_block(
        "cvlc -I rc --rc-host 127.0.0.1:4212 --vout=dummy --aout=dummy \\\n"
        "     --no-video-title-show -vv"
    )
    body(
        "Skrip praktikum_12.py mengirimkan perintah add ke remote control VLC, mengambil "
        "get_time setiap 0,5 detik selama 15 detik, dan mengambil stats pada akhir "
        "jendela untuk membaca demux bytes read, demux bitrate, video decoded, frames "
        "displayed, frames lost, audio decoded, buffers played, dan buffers lost. Saya "
        "mengulang pemutaran tiga kali untuk kondisi normal. Log permintaan server juga "
        "direkam untuk mengetahui varian dan urutan segmen yang benar-benar diminta."
    )
    add_output(
        "Cuplikan log permintaan server pada pemutaran VLC kondisi normal (run 1).",
        "... [20:40:35] \"GET /master.m3u8 HTTP/1.1\" 200 -\n"
        "... [20:40:35] \"GET /hls_360p/playlist.m3u8 HTTP/1.1\" 200 -\n"
        "... [20:40:35] \"GET /hls_360p/seg_000.ts HTTP/1.1\" 200 -\n"
        "... [20:40:36] \"GET /hls_720p/playlist.m3u8 HTTP/1.1\" 200 -\n"
        "... [20:40:36] \"GET /hls_720p/seg_001.ts HTTP/1.1\" 200 -",
    )
    body(
        "Dari log tersebut terlihat bahwa VLC mulai dari varian 360p dan langsung "
        "meminta playlist 720p pada detik berikutnya. Varian 480p tidak muncul dalam "
        "log permintaan."
    )

    heading2("Simulasi Bandwidth Terbatas")
    body(
        "Server normal saya hentikan, lalu saya menjalankan throttle_server.py pada "
        "port yang sama. Server ini membatasi kecepatan pengiriman setiap respons HTTP "
        "menjadi maksimum 1 Mbps."
    )
    code_block("cd hls_input\npython throttle_server.py")
    body(
        "Inti mekanisme throttle adalah pembatasan waktu pengiriman setiap chunk. "
        "Potongan kodenya adalah sebagai berikut."
    )
    code_block(
        "LIMIT_MBPS = 1\n"
        "LIMIT_BYTES_PER_SECOND = LIMIT_MBPS * 1_000_000 / 8\n"
        "CHUNK_SIZE = 16 * 1024\n"
        "...\n"
        "elapsed = time.monotonic() - start_time\n"
        "expected_time = len(chunk) / LIMIT_BYTES_PER_SECOND\n"
        "delay = expected_time - elapsed\n"
        "if delay > 0:\n"
        "    time.sleep(delay)"
    )
    body(
        "Saya memahami bahwa pembatasan tersebut berlaku untuk tiap respons HTTP, bukan "
        "total bandwidth seluruh koneksi yang dibuka pemutar. Setelah server throttle "
        "aktif, saya menjalankan benchmark segmen dan tiga kali pemutaran VLC dengan "
        "urutan yang sama seperti kondisi normal."
    )
    add_output(
        "Cuplikan log server throttle dan permintaan VLC pada kondisi terbatas (run 1).",
        "Server throttling aktif!\n"
        "Batas bandwidth: 1 Mbps\n"
        "Alamat: http://127.0.0.1:8000\n"
        "... [20:41:30] \"GET /master.m3u8 HTTP/1.1\" 200 -\n"
        "... [20:41:30] \"GET /hls_360p/playlist.m3u8 HTTP/1.1\" 200 -\n"
        "... [20:41:30] \"GET /hls_360p/seg_000.ts HTTP/1.1\" 200 -\n"
        "... [20:41:37] \"GET /hls_720p/playlist.m3u8 HTTP/1.1\" 200 -\n"
        "... [20:41:37] \"GET /hls_720p/seg_001.ts HTTP/1.1\" 200 -",
    )
    body(
        "Pada kondisi terbatas, permintaan 720p baru muncul pada detik ke-7 setelah "
        "segmen 360p pertama selesai diunduh. Pola ini saya amati pada ketiga run, dan "
        "varian 480p kembali tidak diminta."
    )

    heading2("Pengukuran Statistik VLC dan Pengamatan ABR")
    body(
        "Saya menjalankan VLC secara headless dan mengirimkan perintah melalui remote "
        "control TCP. Perintah yang setara dengan yang dijalankan skrip adalah sebagai "
        "berikut."
    )
    code_block(
        "add http://127.0.0.1:8000/master.m3u8\n"
        "stats\n"
        "get_time"
    )
    body(
        "Resolusi yang benar-benar diputar saya amati dari log decoder VLC. Baris "
        "Reinit context to WIDTHxHEIGHT menandai perubahan resolusi. Resolusi 640×368 "
        "yang dilaporkan decoder saya petakan ke varian nominal 360p karena merupakan "
        "pembulatan tinggi H.264 pada perangkat pengujian."
    )
    body(
        "Saya mengulang pemutaran tiga kali untuk masing-masing kondisi, masing-masing "
        "selama 15 detik. Karena VLC dijalankan tanpa jendela, statistik diambil dari "
        "log remote control dan tidak ada tangkapan layar GUI. Data setiap run disimpan "
        "di hasil/vlc_normal_runs.json dan hasil/vlc_terbatas_runs.json."
    )

    heading2("Pengukuran Ping dan Benchmark Segmen")
    body(
        "Latency dan jitter jalur eksternal saya ukur dengan ping ke 1.1.1.1 sebanyak "
        "20 paket. Perintah yang saya jalankan adalah sebagai berikut."
    )
    code_block("ping -c 20 -W 2 1.1.1.1")
    body(
        "Ping hanya saya lakukan pada kondisi normal. Throttle_server.py membatasi "
        "respons HTTP dari server lokal, bukan jalur ICMP menuju 1.1.1.1, sehingga "
        "mengulang ping di bawah throttle tidak akan mengukur pengaruh throttle terhadap "
        "jalur HLS. Sebagai gantinya, saya memakai waktu tanggap header respons HLS "
        "(TTFB) dan waktu unduh segmen untuk kondisi terbatas."
    )
    body(
        "Selain ping, saya mengukur waktu unduh 10 segmen 360p dan satu segmen 720p, "
        "yaitu seg_001.ts. Untuk setiap permintaan saya mencatat jumlah byte, TTFB, "
        "waktu total, throughput, durasi media segmen, dan rasio waktu unduh terhadap "
        "durasi media. Segmen 720p seg_001 dipilih karena memiliki bitrate puncak "
        "tertinggi di antara seluruh segmen."
    )

    heading2("Pengolahan Data dan Pembuatan Grafik")
    body(
        "Data JSON dan CSV saya olah menjadi tabel QoS, lalu saya buat enam grafik PNG. "
        "Laporan ini disusun dari data tersebut menggunakan python-docx. Perintah yang "
        "saya jalankan dari folder Pertemuan_12 adalah sebagai berikut."
    )
    code_block(
        "cd Pertemuan_12\n"
        "python praktikum_12.py\n"
        "python buat_grafik.py\n"
        "python buat_laporan.py"
    )
    body(
        "Seluruh data mentah, grafik, dan log tersimpan di folder hasil/. Berkas "
        "utama yang saya gunakan untuk analisis adalah hasil/analisis_hls.json, "
        "hasil/ping_normal.json, hasil/benchmark_ringkasan.json, hasil/vlc_ringkasan.json, "
        "dan hasil/tabel_qos.csv."
    )


def build_hasil_analisis() -> None:
    heading1("Hasil dan Analisis")

    heading2("Karakteristik Varian HLS")
    body(
        f"Pemeriksaan master playlist dan media playlist menunjukkan bahwa ketiga varian "
        f"memiliki {H360['jumlah_segmen']} segmen dengan total durasi "
        f"{fnum(H360['total_durasi_s'], 3)} detik. Ukuran total paket meningkat dari "
        f"{fnum(H360['total_ukuran_mib'], 3)} MiB pada 360p menjadi "
        f"{fnum(H480['total_ukuran_mib'], 3)} MiB pada 480p dan "
        f"{fnum(H720['total_ukuran_mib'], 3)} MiB pada 720p. Rata-rata bitrate aktual "
        f"masing-masing adalah {fnum(H360['bitrate_rata_kbps'], 1)} kbps, "
        f"{fnum(H480['bitrate_rata_kbps'], 1)} kbps, dan "
        f"{fnum(H720['bitrate_rata_kbps'], 1)} kbps. Ringkasan karakteristik ketiga "
        "varian ditunjukkan pada tabel berikut."
    )
    add_table(
        "Ringkasan karakteristik varian HLS pada paket Pertemuan 11.",
        ["Varian", "Resolusi", "BANDWIDTH master (bps)", "Rata-rata aktual (kbps)",
         "Puncak aktual (kbps)"],
        [
            ["360p", H360["resolusi_master"].replace("x", "×"),
             fnum(H360["bandwidth_master_bps"], 0),
             fnum(H360["bitrate_rata_kbps"], 1), fnum(H360["bitrate_puncak_kbps"], 1)],
            ["480p", H480["resolusi_master"].replace("x", "×"),
             fnum(H480["bandwidth_master_bps"], 0),
             fnum(H480["bitrate_rata_kbps"], 1), fnum(H480["bitrate_puncak_kbps"], 1)],
            ["720p", H720["resolusi_master"].replace("x", "×"),
             fnum(H720["bandwidth_master_bps"], 0),
             fnum(H720["bitrate_rata_kbps"], 1), fnum(H720["bitrate_puncak_kbps"], 1)],
        ],
        [2.0, 2.4, 3.9, 3.6, 3.6],
        font_size=11.5,
    )
    body(
        f"Nilai BANDWIDTH master berada di atas rata-rata aktual, tetapi puncak "
        f"segmen justru {fnum(min(ABOVE_MASTER), 1)}–{fnum(max(ABOVE_MASTER), 1)}% di "
        f"atas nilai tersebut. Sebaliknya, rata-rata aktual berada "
        f"{fnum(min(BELOW_MASTER), 1)}–{fnum(max(BELOW_MASTER), 1)}% di bawah nilai "
        f"BANDWIDTH master. Bitrate puncak ketiga varian, yaitu "
        f"{fnum(H360['bitrate_puncak_kbps'], 1)} kbps, "
        f"{fnum(H480['bitrate_puncak_kbps'], 1)} kbps, dan "
        f"{fnum(H720['bitrate_puncak_kbps'], 1)} kbps, semuanya terjadi pada seg_001.ts "
        "yang berdurasi 4,171 detik."
    )
    add_figure(
        "grafik_bitrate_hls.png",
        "Perbandingan BANDWIDTH master, bitrate rata-rata aktual, dan bitrate puncak tiap varian.",
        width_cm=14.2,
    )
    body(
        "Durasi segmen terpanjang adalah 8,341667 detik, lebih panjang daripada "
        "rekomendasi umum 4–6 detik. Empat dari 10 segmen berdurasi 8,342 detik, lima "
        "segmen berdurasi 4,171 detik, dan satu segmen berdurasi 3,972 detik. Pola ini "
        "sama untuk ketiga varian dan menunjukkan bahwa segmen pada paket HLS belum "
        "memiliki durasi yang seragam. Nilai EXT-X-TARGETDURATION pada media playlist "
        "adalah 8, sesuai dengan segmen terpanjang tersebut."
    )

    heading2("Pengukuran Latency dan Jitter")
    body(
        f"Ping 20 paket ke 1.1.1.1 diterima seluruhnya, yaitu {PING['paket_diterima']} "
        f"dari {PING['paket_dikirim']} paket, dengan packet loss "
        f"{fnum(PING['packet_loss_persen'], 0)}%. RTT minimum "
        f"{fnum(PING['min_ms'], 3)} ms, rata-rata {fnum(PING['rata_ms'], 3)} ms, "
        f"maksimum {fnum(PING['max_ms'], 3)} ms, dan mdev {fnum(PING['mdev_ms'], 3)} ms. "
        f"Estimasi jitter dari rata-rata selisih absolut RTT berurutan adalah "
        f"{fnum(PING['jitter_estimasi_ms'], 3)} ms. Sebaran RTT kedua puluh paket "
        "ditunjukkan pada gambar berikut."
    )
    add_figure(
        "grafik_ping_rtt.png",
        f"RTT 20 paket ping ke 1.1.1.1 dengan rata-rata {fnum(PING['rata_ms'], 2)} ms "
        f"dan estimasi jitter {fnum(PING['jitter_estimasi_ms'], 2)} ms.",
        width_cm=14.2,
    )
    body(
        "Latency dan jitter tersebut berasal dari jalur internet eksternal menuju "
        "1.1.1.1, bukan dari jalur lokal menuju server HLS. Nilai ini saya gunakan "
        "sebagai gambaran kondisi jalur eksternal pada saat pengukuran normal. Pada "
        "kondisi terbatas, ping tidak diulang karena throttle_server.py hanya membatasi "
        "respons HTTP dari server lokal. Sebagai gantinya, latency awal jalur HLS "
        "didekati dengan TTFB header respons, sedangkan throughput dan waktu unduh "
        "segmen diukur dengan benchmark pada subbab berikut."
    )

    heading2("Benchmark Unduhan Segmen")
    body(
        f"Pada kondisi normal, 10 segmen 360p dengan total {fnum(BN['total_byte_360p'], 0)} "
        f"byte selesai diunduh dalam {fnum(BN['total_waktu_unduh_360p_s'], 3)} detik. "
        f"Throughput agregatnya mencapai {fnum(BN['throughput_agregat_360p_mbps'], 4)} "
        f"Mbps dan rasio waktu unduh terhadap durasi media hanya "
        f"{fnum(BN['rasio_total_unduh_media'], 4)}. Segmen 720p seg_001 selesai dalam "
        f"{fnum(S720_N['total_ms'] / 1000, 3)} detik dengan throughput "
        f"{fnum(S720_N['throughput_mbps'], 4)} Mbps dan rasio "
        f"{fnum(S720_N['rasio_unduh_media'], 4)}. Pada kondisi terbatas, 10 segmen 360p "
        f"memerlukan {fnum(BT['total_waktu_unduh_360p_s'], 3)} detik, throughput "
        f"agregat turun menjadi {fnum(BT['throughput_agregat_360p_mbps'], 4)} Mbps, dan "
        f"rasio totalnya {fnum(BT['rasio_total_unduh_media'], 4)}. Rincian benchmark "
        "kedua kondisi ditunjukkan pada tabel berikut."
    )
    add_table(
        "Hasil benchmark unduhan 10 segmen 360p dan segmen 720p seg_001 pada kedua kondisi.",
        ["Parameter", "Normal", "Terbatas"],
        [
            ["Throughput 360p (10 segmen)",
             f"{fnum(BN['throughput_agregat_360p_mbps'], 4)} Mbps",
             f"{fnum(BT['throughput_agregat_360p_mbps'], 4)} Mbps"],
            ["Total waktu unduh 360p",
             f"{fnum(BN['total_waktu_unduh_360p_s'], 3)} s",
             f"{fnum(BT['total_waktu_unduh_360p_s'], 3)} s"],
            ["Rasio total unduh / durasi media",
             fnum(BN["rasio_total_unduh_media"], 4),
             fnum(BT["rasio_total_unduh_media"], 4)],
            ["Rasio terburuk satu segmen 360p",
             fnum(BN["rasio_terburuk_unduh_media"], 4),
             fnum(BT["rasio_terburuk_unduh_media"], 4)],
            ["TTFB rata-rata (jitter)",
             f"{fnum(BN['ttfb_rata_ms'], 3)} ms ({fnum(BN['jitter_ttfb_ms'], 3)} ms)",
             f"{fnum(BT['ttfb_rata_ms'], 3)} ms ({fnum(BT['jitter_ttfb_ms'], 3)} ms)"],
            ["Unduh 720p seg_001",
             f"{fnum(S720_N['total_ms'] / 1000, 3)} s",
             f"{fnum(S720_T['total_ms'] / 1000, 3)} s"],
            ["Throughput 720p seg_001",
             f"{fnum(S720_N['throughput_mbps'], 4)} Mbps",
             f"{fnum(S720_T['throughput_mbps'], 4)} Mbps"],
            ["Rasio unduh 720p seg_001",
             fnum(S720_N["rasio_unduh_media"], 4),
             fnum(S720_T["rasio_unduh_media"], 4)],
        ],
        [6.6, 4.4, 4.4],
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.CENTER],
        font_size=11.5,
    )
    body(
        f"Rasio total 0,8618 berarti waktu unduh 10 segmen 360p sekitar 13,8% lebih "
        f"singkat daripada durasi medianya. Namun, rasio segmen terburuk "
        f"{fnum(BT['rasio_terburuk_unduh_media'], 4)} lebih besar dari 1, yang berarti "
        "ada segmen 360p yang memerlukan sekitar 35,6% lebih lama daripada durasi "
        "medianya. Pada 720p seg_001, kondisi terbatas memerlukan "
        f"{fnum(S720_T['total_ms'] / 1000, 3)} detik untuk media 4,171 detik sehingga "
        f"rasionya {fnum(S720_T['rasio_unduh_media'], 4)}. Segmen tersebut datang hampir "
        "empat kali lebih lambat daripada waktu yang tersedia untuk memutarnya."
    )
    add_figure(
        "grafik_benchmark_segmen.png",
        "Throughput agregat dan total waktu unduh 10 segmen 360p pada kondisi normal dan terbatas.",
        width_cm=14.2,
    )
    body(
        f"Throughput kondisi terbatas {fnum(BT['throughput_agregat_360p_mbps'], 4)} Mbps "
        "setara dengan 100,8% batas 1 Mbps. Selisih kecil ini wajar karena batas "
        "diterapkan pada setiap respons dan waktu diukur termasuk overhead HTTP serta "
        "pembulatan waktu. TTFB rata-rata justru lebih rendah pada kondisi terbatas "
        f"({fnum(BT['ttfb_rata_ms'], 3)} ms) daripada kondisi normal "
        f"({fnum(BN['ttfb_rata_ms'], 3)} ms). Hal ini terjadi karena throttle baru "
        "memperlambat pengiriman body berkas setelah header respons dikirim. Dengan "
        "demikian, TTFB saja tidak cukup untuk menilai QoS streaming; waktu selesai "
        "unduh segmen dan throughput total lebih menentukan."
    )

    heading2("Statistik Pemutaran VLC dan Perilaku ABR")
    body(
        "Saya memutar master.m3u8 dengan VLC selama 15 detik untuk setiap run dan "
        "mengulanginya tiga kali pada masing-masing kondisi. Statistik rata-rata tiga "
        "run serta perilaku ABR yang teramati ditunjukkan pada tabel berikut."
    )
    add_table(
        "Statistik VLC rata-rata tiga run dan perilaku ABR yang teramati.",
        ["Parameter", "Normal", "Terbatas"],
        [
            ["Varian yang diminta (log server)", "360p, 720p", "360p, 720p"],
            ["Waktu permintaan 720p", "0–1 detik (rata-rata 0,33 detik)",
             "7 detik pada ketiga run"],
            ["Resolusi awal → akhir", "360p → 720p", "360p → 720p"],
            ["Demux bytes read (KiB)", fnum(VN["demux_kib"], 2), fnum(VT["demux_kib"], 2)],
            ["Demux bitrate (kb/s)", fnum(VN["demux_kbps"], 2), fnum(VT["demux_kbps"], 2)],
            ["Video decoded", fnum(VN["video_decoded"], 2), fnum(VT["video_decoded"], 2)],
            ["Frames displayed", fnum(VN["frames_displayed"], 2), fnum(VT["frames_displayed"], 2)],
            ["Frames lost", "0", "0,33 (0; 0; 1)"],
            ["Audio decoded", fnum(VN["audio_decoded"], 2), fnum(VT["audio_decoded"], 2)],
            ["Audio buffers played", fnum(VN["audio_played"], 2), fnum(VT["audio_played"], 2)],
            ["Audio buffers lost", "0", "0"],
            ["Lag akhir get_time (s)", fnum(VN["lag_akhir_s"], 2), fnum(VT["lag_akhir_s"], 2)],
            ["Total durasi stall (s)", "0", fnum(VT["total_durasi_stall_s"], 2)],
            ["Stall terpanjang rata-rata (s)", "0", fnum(VT["stall_terlama_s"], 2)],
            ["Jumlah stall per run", "0", "1; 1; 2 (rata-rata 1,33)"],
        ],
        [6.0, 4.8, 4.8],
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.CENTER],
        font_size=10.8,
    )
    body(
        f"Pada kondisi normal, ketiga run memperoleh demux {fnum(VN['demux_kib'], 2)} "
        f"KiB, video decoded {fnum(VN['video_decoded'], 2)}, frames displayed "
        f"{fnum(VN['frames_displayed'], 2)}, dan audio buffers played "
        f"{fnum(VN['audio_played'], 2)}. Tidak ada frame maupun audio yang hilang, lag "
        f"akhir rata-rata {fnum(VN['lag_akhir_s'], 2)} detik, dan tidak ada stall. VLC "
        "memulai pemutaran dari 360p, lalu langsung meminta 720p pada detik ke-0 sampai "
        "ke-1 dan memutar 720p tanpa terputus selama jendela pengamatan."
    )
    body(
        f"Pada kondisi terbatas, lag akhir meningkat menjadi {fnum(VT['lag_akhir_s'], 2)} "
        f"detik dan total durasi stall rata-rata {fnum(VT['total_durasi_stall_s'], 2)} "
        "detik. Data per run adalah 6,069 detik pada run 1, 6,064 detik pada run 2, dan "
        "6,565 detik pada run 3. Run 3 memiliki dua plateau, yaitu 1,5 detik dan 5,065 "
        "detik, sehingga stall terpanjangnya 5,065 detik; dua run lainnya memiliki stall "
        "terpanjang 6,069 dan 6,064 detik. Rata-rata stall terpanjang menjadi "
        f"{fnum(VT['stall_terlama_s'], 2)} detik. Demux bytes read turun dari "
        f"{fnum(VN['demux_kib'], 2)} KiB menjadi {fnum(VT['demux_kib'], 2)} KiB "
        "(tersisa sekitar 31,8%), sedangkan frames displayed turun dari "
        f"{fnum(VN['frames_displayed'], 2)} menjadi {fnum(VT['frames_displayed'], 2)} "
        "(tersisa sekitar 62,7%)."
    )
    add_figure(
        "grafik_progres_pemutaran.png",
        "Progres waktu putar VLC terhadap waktu dinding; area oranye menandai stall 6,07 "
        "detik pada run pertama kondisi terbatas.",
        width_cm=14.2,
    )
    body(
        "Pada kedua kondisi, VLC memilih urutan varian yang sama, yaitu 360p lalu 720p, "
        "dan tidak pernah meminta 480p. Pada kondisi terbatas, permintaan 720p baru "
        "muncul pada detik ke-7 setelah segmen 360p pertama selesai diunduh. Setelah "
        "itu VLC tertahan sekitar 6 detik ketika mencoba memutar 720p. Segmen "
        "720p seg_001 yang berdurasi media 4,171 detik memerlukan 16,296 detik untuk "
        "diunduh, sehingga mustahil diputar real-time pada batas 1 Mbps. Selama jendela "
        "15 detik VLC belum sempat menurunkan varian kembali. Keputusan menaikkan "
        "bitrate ke 720p terlalu agresif untuk kondisi bandwidth tersebut."
    )
    body(
        f"Frames lost pada kondisi terbatas rata-rata hanya {fnum(VT['frames_lost'], 2)}, "
        "yaitu 0, 0, dan 1 pada tiga run, sedangkan audio buffers lost 0. Gejala utama "
        "QoS yang memburuk bukanlah kehilangan frame yang dilaporkan penghitung VLC, "
        "melainkan waktu putar yang berhenti (stall), berkurangnya byte yang mencapai "
        "demux, dan turunnya jumlah frame yang ditampilkan selama 15 detik. Nilai "
        "input bytes read 0 KiB dan input bitrate 0 kb/s juga bukan throughput jaringan; "
        "keduanya adalah penghitung internal VLC yang tidak relevan pada mode "
        "pemutaran ini sehingga throughput harus dibaca dari benchmark HTTP."
    )

    heading2("Perbandingan QoS Normal dan Terbatas")
    body(
        "Saya merangkum parameter QoS utama dari kedua kondisi untuk melihat hubungan "
        "antara kinerja jaringan dan pengalaman pemutaran. Ringkasannya ditunjukkan "
        "pada tabel berikut."
    )
    add_table(
        "Perbandingan parameter QoS kondisi normal dan bandwidth terbatas.",
        ["Parameter QoS", "Normal", "Terbatas", "Sumber/Catatan"],
        [
            ["Throughput 360p", f"{fnum(BN['throughput_agregat_360p_mbps'], 4)} Mbps",
             f"{fnum(BT['throughput_agregat_360p_mbps'], 4)} Mbps", "Benchmark 10 segmen"],
            ["Latency/jitter ping 1.1.1.1", "36,808 ms / 14,626 ms", "Tidak diukur",
             "Jalur eksternal; bukan jalur HLS lokal"],
            ["TTFB HLS rata-rata", f"{fnum(BN['ttfb_rata_ms'], 3)} ms",
             f"{fnum(BT['ttfb_rata_ms'], 3)} ms", "Hanya header respons"],
            ["Bitrate konten yang diputar",
             "720p: rata-rata 2.390,9 kbps; puncak 3.919,7 kbps", "Sama",
             "Kedua kondisi memilih 720p"],
            ["Buffering/stall VLC", "0 detik",
             "Total 6,23 detik; stall terpanjang 5,73 detik", "Tiga run masing-masing 15 detik"],
            ["Lag akhir get_time", f"{fnum(VN['lag_akhir_s'], 2)} detik",
             f"{fnum(VT['lag_akhir_s'], 2)} detik", "Waktu dinding dikurangi waktu putar"],
            ["Frames displayed / lost", f"{fnum(VN['frames_displayed'], 2)} / 0",
             f"{fnum(VT['frames_displayed'], 2)} / {fnum(VT['frames_lost'], 2)}", "Rata-rata tiga run"],
            ["Audio buffers played / lost", f"{fnum(VN['audio_played'], 2)} / 0",
             f"{fnum(VT['audio_played'], 2)} / 0", "Rata-rata tiga run"],
            ["Demux bytes read", f"{fnum(VN['demux_kib'], 2)} KiB",
             f"{fnum(VT['demux_kib'], 2)} KiB", "Indikator internal VLC"],
        ],
        [4.2, 3.4, 3.8, 4.1],
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT,
                WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=10.2,
    )
    body(
        "Tabel 4 menunjukkan bahwa kinerja jaringan dan kualitas pemutaran tidak "
        "bergerak dengan arah yang sama. Pada kondisi terbatas, throughput 360p masih "
        "1,0077 Mbps dan total unduhan 10 segmen hanya 86,18% dari durasi medianya. "
        "Meskipun demikian, pengalaman pemutaran VLC jauh menurun: frames displayed "
        "tinggal 62,7%, demux bytes tinggal 31,8%, lag akhir naik dari 1,57 menjadi "
        "8,23 detik, dan muncul stall total 6,23 detik. Angka throughput agregat yang "
        "tampak memadai menyembunyikan masalah pada level segmen, pilihan varian, dan "
        "buffer."
    )
    body(
        "Hal ini menegaskan perbedaan antara QoS jaringan dan Quality of Experience "
        "(QoE) pengguna. Throughput, latency, dan packet loss adalah parameter jaringan, "
        "sedangkan QoE streaming juga dipengaruhi oleh waktu mulai putar, jumlah dan "
        "durasi rebuffering, resolusi yang benar-benar tampil, serta kestabilan bitrate. "
        "QoS yang dinilai hanya dari satu metrik dapat memberi kesimpulan yang "
        "menyesatkan."
    )

    heading2("Faktor Penyebab dan Keterbatasan Pengukuran")
    body("Berdasarkan data di atas, saya mengidentifikasi beberapa faktor penyebab:")
    bullet("Ketidakcukupan headroom varian terendah. Rata-rata 360p adalah 868,5 kbps "
           "atau sekitar 86,9% dari batas 1 Mbps, sementara puncaknya 1.369,9 kbps. Pada "
           "jaringan 1 Mbps yang ketat, varian ini tidak memiliki ruang aman untuk burst "
           "segmen.")
    bullet("BANDWIDTH master lebih rendah daripada puncak aktual. Nilai 1; 1,6; dan "
           "2,8 Mbps memang di atas rata-rata, tetapi puncak segmen 37,0–43,5% di atas "
           "nilai tersebut. Master playlist memberi gambaran kebutuhan bandwidth yang "
           "terlalu optimistis.")
    bullet("Segmen panjang dan tidak seragam. Empat segmen berdurasi 8,342 detik, lebih "
           "panjang daripada rekomendasi umum 4–6 detik. Semakin panjang segmen, semakin "
           "lama pemutar menunggu satu unduhan selesai sebelum dapat mengukur throughput "
           "dan bereaksi.")
    bullet("Kebijakan ABR terlalu agresif. VLC melompat dari 360p langsung ke 720p dan "
           "melewati 480p. Pada batas 1 Mbps, keputusan tersebut tidak mempertimbangkan "
           "buffer dan throughput secara konservatif.")
    bullet("Throttle tidak agregat. Setiap respons HTTP mendapat jatah 1 Mbps sendiri, "
           "bukan total bandwidth seluruh koneksi. Pemutar yang membuka beberapa koneksi "
           "dapat memperoleh throughput lebih dari 1 Mbps, sehingga kondisi uji belum "
           "setara dengan jaringan 1 Mbps yang dibatasi pada antarmuka atau router.")
    bullet("Keterbatasan pengamatan. Pengujian memakai loopback tanpa emulasi packet "
           "loss atau delay jaringan; ping eksternal tidak melewati jalur yang sama "
           "dengan HLS lokal; pemutaran headless berlangsung 3 × 15 detik per kondisi "
           "tanpa tangkapan layar GUI. Hasil ini berlaku untuk kondisi yang diuji dan "
           "belum mencakup siklus ABR jangka panjang.")
    body(
        "Dengan keterbatasan tersebut, temuan utama tetap konsisten: pada batas 1 Mbps "
        "per respons, paket HLS aktual belum mampu diputar stabil oleh VLC karena "
        "kombinasi puncak bitrate, segmen panjang, dan keputusan ABR yang terlalu "
        "optimistis."
    )

    heading2("Rekomendasi Konfigurasi Streaming")
    body(
        "Rekomendasi saya susun berdasarkan temuan terukur: durasi segmen maksimum "
        "8,342 detik, puncak bitrate melebihi BANDWIDTH master, varian 360p belum aman "
        "pada batas 1 Mbps, dan ABR VLC melompat dari 360p ke 720p. Saya membagi "
        "rekomendasi menjadi segmentasi, tangga bitrate, mekanisme ABR, dan metode uji."
    )
    body(
        "Durasi sepuluh segmen HLS yang saya ukur ditunjukkan pada gambar berikut. "
        "Grafik ini memperlihatkan bahwa empat segmen berdurasi 8,342 detik dan pola "
        "durasi tersebut sama untuk ketiga varian."
    )
    add_figure(
        "grafik_durasi_segmen.png",
        "Durasi sepuluh segmen HLS; empat segmen berdurasi 8,342 detik dan pola durasi "
        "sama untuk semua varian.",
        width_cm=14.2,
    )
    body(
        "Saya menyarankan durasi segmen 4–6 detik dengan keyframe yang dipaksa pada "
        "batas segmen. Segmen 8,342 detik memperbesar waktu tunggu satu siklus ABR dan "
        "membuat respons terhadap perubahan bandwidth lebih lambat. Segmen yang terlalu "
        "pendek, misalnya kurang dari 4 detik, juga tidak disarankan karena menambah "
        "jumlah permintaan dan overhead HTTP. Contoh pengaturan encoder yang dapat "
        "digunakan untuk menghasilkan segmen 4 detik adalah sebagai berikut."
    )
    code_block(
        "ffmpeg -i input.mp4 -c:v libx264 -preset veryfast -g 120 -keyint_min 120 \\\n"
        "  -sc_threshold 0 -force_key_frames \"expr:gte(t,n_forced*4)\" \\\n"
        "  -hls_time 4 -hls_list_size 0 -hls_playlist_type vod \\\n"
        "  -hls_segment_filename \"seg_%03d.ts\" playlist.m3u8"
    )
    body(
        "Perintah tersebut adalah contoh untuk encode ulang, bukan perintah yang saya "
        "jalankan pada paket HLS aktual. Setelah encode ulang, saya perlu memeriksa "
        "kembali semua nilai EXTINF agar berada pada 4–6 detik serta menyesuaikan "
        "EXT-X-TARGETDURATION."
    )
    body(
        "Untuk tangga bitrate, tiga varian yang ada perlu memperhitungkan puncak, bukan "
        "hanya rata-rata. Jika paket saat ini dipertahankan tanpa encode ulang, nilai "
        "BANDWIDTH master yang lebih jujur adalah sekitar 1,5; 2,5; dan 4,3 Mbps, yaitu "
        "puncak terukur ditambah margin sekitar 10%. Namun, memperbaiki master playlist "
        "saja tidak cukup karena puncak 360p sebesar 1.369,9 kbps tetap melampaui batas "
        "1 Mbps. Saya menyarankan penambahan varian terendah, misalnya 240p, atau "
        "penurunan target bitrate 360p disertai pembatasan puncak encoder. Contoh target "
        "tangga bitrate saya tunjukkan pada tabel berikut."
    )
    add_table(
        "Contoh target tangga bitrate dan BANDWIDTH untuk lingkungan jaringan 1 Mbps.",
        ["Varian", "Resolusi", "Target video", "Audio", "Target puncak total",
         "BANDWIDTH disarankan"],
        [
            ["240p", "426×240", "250–300 kbps", "64 kbps", "≤ 450 kbps", "550.000 bps"],
            ["360p", "640×360", "480–560 kbps", "96 kbps", "≤ 750 kbps", "900.000 bps"],
            ["480p", "854×480", "1,0–1,2 Mbps", "128 kbps", "≤ 1,45 Mbps", "1.600.000 bps"],
            ["720p", "1280×720", "1,9–2,2 Mbps", "128 kbps", "≤ 2,55 Mbps", "2.800.000 bps"],
        ],
        [1.5, 1.8, 2.6, 1.7, 2.9, 3.0],
        font_size=9.5,
    )
    body(
        "Angka pada Tabel 5 adalah target re-encode yang saya rekomendasikan, bukan "
        "hasil encode ulang yang sudah terukur. Puncak total mencakup video, audio, dan "
        "perkiraan overhead kontainer. Nilai BANDWIDTH master sebaiknya diisi sedikit "
        "di atas puncak total terukur, bukan di bawah rata-rata. Pembatasan puncak dapat "
        "dilakukan pada encoder dengan kombinasi -b:v, -maxrate, dan -bufsize; misalnya "
        "untuk 360p, target video 480–560 kbps dengan -maxrate 560k dan -bufsize sekitar "
        "dua kali maxrate, ditambah audio 96 kbps."
    )
    body("Untuk mekanisme ABR, saya memberikan beberapa rekomendasi berikut:")
    bullet("Mulai dari varian rendah atau batasi estimasi awal. Pemutar sebaiknya tidak "
           "naik varian sebelum memiliki minimal dua segmen terukur dan buffer yang "
           "mencukupi.")
    bullet("Gunakan throughput rata-rata bergerak dan tingkat buffer. Estimasi throughput "
           "dihitung dari 2–3 segmen terakhir dan dikombinasikan dengan level buffer. "
           "Faktor keamanan 0,7–0,8 dari estimasi throughput lazim dipakai sebelum "
           "menaikkan bitrate.")
    bullet("Naik bertahap antar-varian. Dari 360p sebaiknya naik ke 480p terlebih dahulu, "
           "lalu ke 720p hanya jika throughput beberapa segmen berturut-turut mencukupi. "
           "Lompatan 360p ke 720p tanpa 480p seperti yang teramati pada VLC perlu "
           "dihindari.")
    bullet("Turun lebih cepat daripada naik. Jika rasio waktu unduh segmen melewati 1 "
           "atau buffer turun di bawah ambang aman, varian harus diturunkan sebelum stall "
           "terjadi. Pada batas 1 Mbps, batas atas praktis adalah 360p dengan encoder "
           "yang puncaknya sudah dibatasi, bukan 720p.")
    bullet("Verifikasi perilaku pemutar. VLC memiliki modul adaptif sendiri dan "
           "perilakunya di lingkungan headless dapat berbeda dari desktop. Saya perlu "
           "membandingkan beberapa konfigurasi pemutar atau pemutar HLS lain yang "
           "mendukung pengaturan buffer dan throughput sebelum menetapkan kebijakan "
           "produksi.")
    body(
        "Agar rekomendasi tervalidasi, pengujian perlu diulang dengan pembatasan "
        "bandwidth agregat, misalnya queue token bucket bersama, tc/netem pada antarmuka "
        "atau router, atau network emulator. Durasi pengamatan sebaiknya minimal 60 detik "
        "atau beberapa siklus segmen dengan 3–5 pengulangan per kondisi. Saya juga "
        "menyarankan membandingkan kondisi 0,75; 1; 2; dan 5 Mbps, mencatat waktu "
        "perpindahan varian, jumlah rebuffer, lama stall, dan resolusi yang ditampilkan, "
        "serta melengkapi bukti GUI jika lingkungan desktop tersedia."
    )
    add_table(
        "Matriks temuan, bukti, dan rekomendasi perbaikan.",
        ["Temuan", "Bukti terukur", "Rekomendasi"],
        [
            ["Segmen terlalu panjang",
             "4 dari 10 segmen berdurasi 8,342 detik; target 4–6 detik",
             "Seragamkan segmen 4–6 detik dan paksa keyframe pada batas segmen"],
            ["BANDWIDTH master lebih rendah daripada puncak",
             "Puncak 1.369,9; 2.295,9; 3.919,7 kbps vs master 1; 1,6; 2,8 Mbps",
             "Hitung ulang BANDWIDTH dari puncak terukur atau batasi puncak encoder"],
            ["360p belum aman di batas 1 Mbps",
             "Puncak 360p 1.369,9 kbps; rasio terburuk 1,3562",
             "Tambah varian 240p atau batasi puncak 360p dengan target total ≤ 750 kbps"],
            ["ABR melompat ke 720p",
             "480p tidak diminta; 720p diminta detik ke-7; stall total rata-rata 6,23 detik",
             "Gunakan estimasi throughput dan buffer, naik bertahap, turun sebelum stall"],
            ["Throttle per respons dan pengujian pendek",
             "Batas per respons; 3×15 detik; ping terbatas tidak diukur; tanpa screenshot GUI",
             "Uji dengan pembatas bandwidth agregat, perpanjang pengamatan, lengkapi bukti GUI bila tersedia"],
        ],
        [3.3, 5.0, 7.2],
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT,
                WD_ALIGN_PARAGRAPH.LEFT],
        font_size=10.0,
    )


def build_pembahasan() -> None:
    heading1("Pembahasan Pertanyaan Analisis")
    numbered([
        "Perbedaan utama antara QoS dan QoE terletak pada sudut pandang penilaian. QoS "
        "berfokus pada parameter jaringan seperti throughput, latency, jitter, packet "
        "loss, dan kemampuan server menyajikan data. QoE berfokus pada pengalaman saya "
        "sebagai pengguna, misalnya waktu mulai putar, jumlah rebuffering, resolusi yang "
        "benar-benar tampil, dan kenyamanan menonton. Pada praktikum ini throughput 360p "
        "kondisi terbatas masih 1,0077 Mbps, tetapi QoE pemutaran VLC tetap memburuk "
        "karena terjadi stall total 6,23 detik dan frames displayed turun dari 819,67 "
        "menjadi 514,00.",

        "Latency adalah waktu tunda dari permintaan hingga respons atau data diterima. "
        "Pada streaming, latency yang tinggi memperlambat waktu mulai putar dan respons "
        "pemutar terhadap perubahan jaringan. Jitter adalah variasi latency antarpaket "
        "atau antarpermintaan; jitter yang tinggi membuat kedatangan data tidak stabil "
        "sehingga buffer lebih sulit dijaga. Packet loss mengurangi data yang diterima "
        "dan dapat memicu penurunan kualitas atau pengulangan unduhan. Throughput "
        "menentukan seberapa cepat segmen dapat diunduh, sedangkan buffering adalah "
        "mekanisme pemutar untuk menyerap ketidakstabilan tersebut. Jika throughput turun "
        "atau segmen datang lebih lambat daripada durasi medianya, buffer dapat habis dan "
        "terjadi stall.",

        f"Hasil ping 20 paket ke 1.1.1.1 menunjukkan packet loss 0%, RTT rata-rata "
        f"{fnum(PING['rata_ms'], 3)} ms, dan estimasi jitter "
        f"{fnum(PING['jitter_estimasi_ms'], 3)} ms. Nilai ini menunjukkan bahwa jalur "
        "internet eksternal pada saat pengukuran cukup stabil, meskipun terdapat variasi "
        "RTT yang cukup lebar antara 16,426 ms dan 66,252 ms. Ping tidak diulang pada "
        "kondisi throttle karena throttle_server.py hanya membatasi respons HTTP server "
        "lokal, bukan jalur ICMP menuju 1.1.1.1. Untuk kondisi terbatas saya memakai "
        "TTFB HLS dan waktu unduh segmen; TTFB rata-rata 6,967 ms hanya mengukur header, "
        "sedangkan waktu unduh 720p seg_001 mencapai 16,296 detik untuk media 4,171 "
        "detik.",

        "Pada kondisi terbatas, VLC memulai dari 360p lalu meminta 720p pada detik ke-7 "
        "setelah segmen 360p pertama selesai diunduh. Varian 480p tidak pernah diminta. "
        "Penyebab internal tepatnya bergantung pada algoritma ABR VLC dan tidak dapat "
        "saya pastikan tanpa memeriksa modul pemutar tersebut. Namun, data pengukuran "
        "menunjukkan bahwa keputusan itu tidak sesuai dengan kapasitas 1 Mbps. Master "
        "playlist mencantumkan BANDWIDTH 2,8 Mbps untuk 720p, lebih tinggi daripada "
        "kapasitas jaringan, sedangkan puncak aktual 3,9197 Mbps berada sekitar 40% di "
        "atas nilai BANDWIDTH tersebut. Ketidaksesuaian antara deklarasi, puncak aktual, dan "
        "estimasi throughput pemutar dapat membuat pemilih varian terlalu optimistis. "
        "Akibatnya segmen 720p tidak dapat diunduh real-time dan pemutaran tertahan.",

        "Varian 480p tidak pernah diminta karena VLC melompat langsung dari 360p ke "
        "720p. Lompatan ini melewati satu tingkat kualitas yang seharusnya menjadi "
        "langkah antara sebelum naik ke 720p. Pada jaringan yang bandwidth-nya berubah, "
        "kenaikan bertahap memberi pemutar kesempatan memverifikasi throughput pada "
        "setiap tingkat dan mengurangi risiko stall. Sebaliknya, penurunan varian "
        "sebaiknya dilakukan lebih cepat daripada kenaikan agar buffer tidak habis. "
        "Karena itu, logika ABR yang hanya mengandalkan estimasi optimistis tanpa "
        "mempertimbangkan buffer dan riwayat unduhan perlu diperbaiki.",

        "Durasi segmen memengaruhi kecepatan reaksi ABR karena pemutar biasanya "
        "mengukur throughput dari segmen yang selesai diunduh. Segmen 8,342 detik "
        "berarti pemutar harus menunggu lebih lama sebelum memperoleh sampel throughput "
        "baru dan mengubah pilihan bitrate. Pada kondisi terbatas, segmen 720p seg_001 "
        "memerlukan 16,296 detik untuk diunduh padahal durasi medianya 4,171 detik, "
        "sehingga rasionya 3,9071. Dengan segmen yang lebih pendek dan seragam pada "
        "4–6 detik, pemutar dapat mengumpulkan sampel lebih cepat, bereaksi lebih awal, "
        "dan mengurangi panjang stall. Namun, segmen yang terlalu pendek juga menambah "
        "jumlah permintaan HTTP sehingga perlu dipilih rentang yang seimbang.",

        "Nilai BANDWIDTH pada master playlist penting karena menjadi informasi awal bagi "
        "pemilih varian tentang kebutuhan bandwidth setiap kualitas. Nilai tersebut "
        "seharusnya mencerminkan kebutuhan puncak, termasuk audio dan overhead "
        "kontainer, bukan hanya rata-rata. Pada paket yang saya uji, puncak aktual "
        "berada 37,0–43,5% di atas nilai BANDWIDTH master. Jika pemutar memakai nilai itu "
        "sebagai acuan konservatif, pemutar dapat menganggap 720p lebih ringan daripada "
        "kenyataannya. Saya menyarankan BANDWIDTH master dihitung dari puncak terukur "
        "ditambah margin, misalnya sekitar 1,5; 2,5; dan 4,3 Mbps untuk paket saat ini, "
        "atau puncak encoder dibatasi terlebih dahulu.",

        "Pengujian ini belum mewakili jaringan 1 Mbps secara penuh karena throttle "
        "membatasi setiap respons HTTP, bukan total bandwidth seluruh koneksi. Selain "
        "itu, pengujian hanya memakai loopback, berlangsung 3 × 15 detik per kondisi, "
        "dan VLC dijalankan headless tanpa tangkapan layar GUI. Ping kondisi terbatas "
        "juga tidak diukur karena throttle tidak memengaruhi jalur ICMP. Meskipun "
        "demikian, hasil ini tetap menunjukkan bahwa paket HLS aktual belum stabil pada "
        "batas 1 Mbps per respons. Untuk pengujian lanjutan saya menyarankan pembatas "
        "bandwidth agregat, durasi pengamatan minimal 60 detik, lebih banyak pengulangan, "
        "pencatatan packet trace, serta bukti GUI statistik VLC jika lingkungan desktop "
        "tersedia.",
    ])


def build_kesimpulan() -> None:
    heading1("Kesimpulan")
    body(
        "Berdasarkan praktikum yang telah saya lakukan, QoS streaming tidak dapat "
        "dinilai hanya dari throughput rata-rata. Paket HLS yang saya uji memiliki tiga "
        "varian dengan rata-rata bitrate 868,5 kbps untuk 360p, 1.429,8 kbps untuk 480p, "
        "dan 2.390,9 kbps untuk 720p. Nilai BANDWIDTH pada master playlist, yaitu 1; "
        "1,6; dan 2,8 Mbps, berada di atas rata-rata aktual, tetapi puncak segmen "
        "37,0–43,5% di atas nilai tersebut. Segmen terpanjang juga mencapai 8,342 detik, lebih panjang "
        "daripada rentang yang saya rekomendasikan."
    )
    body(
        "Pada kondisi normal, ping 20 paket ke 1.1.1.1 tidak mengalami packet loss dengan "
        "RTT rata-rata 36,808 ms dan estimasi jitter 14,626 ms. Benchmark 10 segmen 360p "
        "mencapai throughput 189,2992 Mbps dan pemutaran VLC tidak mengalami stall. Pada "
        "kondisi bandwidth terbatas 1 Mbps per respons, throughput 360p turun menjadi "
        "1,0077 Mbps dan QoS pemutaran menurun secara nyata. Demux bytes read turun "
        "menjadi 31,8%, frames displayed menjadi 62,7%, lag akhir meningkat dari 1,57 "
        "menjadi 8,23 detik, dan total stall rata-rata mencapai 6,23 detik."
    )
    body(
        "VLC 3.0.24 memilih urutan varian yang sama pada kedua kondisi, yaitu 360p lalu "
        "720p, dan tidak pernah meminta 480p. Pada kondisi terbatas, permintaan 720p "
        "muncul pada detik ke-7, tepat setelah segmen 360p pertama selesai. Segmen 720p "
        "seg_001 yang berdurasi media 4,171 detik memerlukan 16,296 detik untuk diunduh, "
        "sehingga keputusan tersebut tidak layak untuk batas 1 Mbps. Stall menjadi "
        "gejala utama yang teramati, bukan frame loss."
    )
    body(
        "Dengan demikian, praktikum ini membantu saya memahami hubungan antara "
        "throughput jaringan, latency, jitter, durasi segmen, deklarasi BANDWIDTH, "
        "keputusan ABR, dan QoE pengguna. Saya merekomendasikan segmentasi 4–6 detik, "
        "pembatasan puncak bitrate encoder, BANDWIDTH master berbasis puncak terukur, "
        "penambahan varian rendah atau penurunan target 360p, serta logika ABR yang "
        "mempertimbangkan throughput dan buffer secara konservatif. Pengujian lanjutan "
        "perlu memakai pembatas bandwidth agregat dan durasi pengamatan yang lebih "
        "panjang agar rekomendasi tersebut dapat divalidasi."
    )


def main() -> None:
    configure_document()
    build_cover()
    build_tujuan()
    build_alat_bahan()
    build_langkah_kerja()
    build_hasil_analisis()
    build_pembahasan()
    build_kesimpulan()

    props = doc.core_properties
    props.title = "Laporan Praktikum Sistem Multimedia - Pertemuan 12"
    props.subject = "Analisis QoS dan Adaptive Bitrate (ABR) Streaming"
    props.author = "Fugi Kusnaedi"
    props.last_modified_by = "Fugi Kusnaedi"
    props.keywords = "QoS, ABR, HLS, VLC, streaming, Praktikum 12"
    props.comments = (
        "Disusun mengikuti gaya template Laporan Praktikum Sistem Multimedia; "
        "data berasal dari folder hasil/."
    )

    doc.save(OUTPUT)
    print(f"Dibuat: {OUTPUT.name} ({OUTPUT.stat().st_size / 1024:.1f} KiB)")
    print(f"Jumlah tabel: {TABLE_NO}, gambar: {FIGURE_NO}, keluaran: {OUTPUT_NO}")


if __name__ == "__main__":
    main()
