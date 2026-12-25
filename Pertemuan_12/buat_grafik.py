#!/usr/bin/env python3
"""Membuat grafik laporan Pertemuan 12 dari hasil pengukuran JSON/CSV.

Jalankan setelah praktikum_12.py:

    python buat_grafik.py

Hanya membutuhkan Pillow (PIL). Hasil grafik disimpan di hasil/.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
HASIL = BASE / "hasil"
FONT_DIR = Path("/data/data/com.termux/files/usr/share/fonts/TTF")
FONT_REGULAR = FONT_DIR / "DejaVuSans.ttf"
FONT_BOLD = FONT_DIR / "DejaVuSans-Bold.ttf"
FONT_MONO = FONT_DIR / "DejaVuSansMono.ttf"

INK = (31, 41, 55)
MUTED = (107, 114, 128)
GRID = (229, 231, 235)
AXIS = (75, 85, 99)
NAVY = (18, 53, 91)
BLUE = (46, 111, 173)
ORANGE = (230, 126, 34)
GREEN = (46, 139, 87)
RED = (192, 57, 43)
GRAY = (156, 163, 175)
BG = (255, 255, 255)


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    if mono:
        return ImageFont.truetype(str(FONT_MONO), size)
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REGULAR), size)


def save(image: Image.Image, name: str) -> None:
    path = HASIL / name
    image.save(path, "PNG", optimize=True)
    print("dibuat:", path.relative_to(BASE))


def dashed_line(draw, xy, fill, width=2, dash=14, gap=10):
    x1, y1, x2, y2 = xy
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length == 0:
        return
    ux, uy = dx / length, dy / length
    position = 0
    while position < length:
        end = min(position + dash, length)
        draw.line(
            [(x1 + ux * position, y1 + uy * position), (x1 + ux * end, y1 + uy * end)],
            fill=fill,
            width=width,
        )
        position += dash + gap


def centered_text(draw, xy, text, fnt, fill=INK):
    x, y = xy
    box = draw.textbbox((0, 0), text, font=fnt)
    draw.text((x - (box[2] - box[0]) / 2, y), text, font=fnt, fill=fill)


def right_text(draw, xy, text, fnt, fill=INK):
    x, y = xy
    box = draw.textbbox((0, 0), text, font=fnt)
    draw.text((x - (box[2] - box[0]), y), text, font=fnt, fill=fill)


def chart_struktur():
    lines = [
        "Pertemuan_12/",
        "├── hls_input/",
        "│   ├── master.m3u8",
        "│   ├── throttle_server.py",
        "│   ├── hls_360p/  playlist.m3u8 + seg_000.ts ... seg_009.ts",
        "│   ├── hls_480p/  playlist.m3u8 + seg_000.ts ... seg_009.ts",
        "│   └── hls_720p/  playlist.m3u8 + seg_000.ts ... seg_009.ts",
        "├── praktikum_12.py",
        "├── buat_grafik.py",
        "├── buat_laporan.py",
        "├── Laporan_Pertemuan_12_QoS_ABR.docx",
        "└── hasil/",
        "    ├── analisis_hls.csv / .json",
        "    ├── ping_normal.json + ping_rtt.csv",
        "    ├── benchmark_segmen_normal/terbatas.csv",
        "    ├── vlc_normal_runs.json / vlc_terbatas_runs.json",
        "    ├── vlc_ringkasan.json",
        "    ├── tabel_qos.csv / .json",
        "    └── grafik_*.png",
    ]
    width, height = 1700, 1080
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((45, 40, width - 45, height - 40), radius=18, outline=AXIS, width=3, fill=(249, 250, 251))
    draw.text((90, 72), "Struktur Folder Praktikum Pertemuan 12", font=font(40, bold=True), fill=NAVY)
    mono = font(31, mono=True)
    y = 155
    for index, line in enumerate(lines):
        color = NAVY if index == 0 else INK
        draw.text((95, y), line, font=mono, fill=color)
        y += 46
    save(image, "grafik_struktur_folder.png")


def chart_bitrate():
    data = json.loads((HASIL / "analisis_hls.json").read_text())["varian"]
    labels = [v["varian"] for v in data]
    declared = [v["bandwidth_master_bps"] / 1_000_000 for v in data]
    average = [v["bitrate_rata_kbps"] / 1000 for v in data]
    peak = [v["bitrate_puncak_kbps"] / 1000 for v in data]

    width, height = 1800, 1080
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    left, top, right, bottom = 160, 190, 1700, 870
    ymax = 4.4

    draw.text((left, 60), "Bitrate Varian HLS: Master, Rata-rata Aktual, dan Puncak", font=font(42, bold=True), fill=NAVY)
    draw.text((left, 118), "Nilai BANDWIDTH di master playlist dibandingkan hasil pengukuran ukuran segmen", font=font(25), fill=MUTED)

    def ypos(value):
        return bottom - (value / ymax) * (bottom - top)

    for tick in [i * 0.5 for i in range(0, 9)]:
        y = ypos(tick)
        draw.line((left, y, right, y), fill=GRID, width=2)
        right_text(draw, (left - 18, y - 16), f"{tick:.1f}", font(24), MUTED)
    draw.line((left, bottom, right, bottom), fill=AXIS, width=3)
    draw.line((left, top, left, bottom), fill=AXIS, width=3)
    draw.text((left, 158), "Mbps", font=font(24, bold=True), fill=MUTED)

    series = [
        ("BANDWIDTH master", declared, GRAY),
        ("Rata-rata aktual", average, BLUE),
        ("Puncak segmen", peak, ORANGE),
    ]
    group_width = (right - left) / len(labels)
    bar_width = 105
    gap = 24
    total_width = bar_width * 3 + gap * 2
    for gi, label in enumerate(labels):
        center = left + group_width * (gi + 0.5)
        start = center - total_width / 2
        for si, (name, values, color) in enumerate(series):
            value = values[gi]
            x0 = start + si * (bar_width + gap)
            y0 = ypos(value)
            draw.rounded_rectangle((x0, y0, x0 + bar_width, bottom), radius=7, fill=color)
            centered_text(draw, (x0 + bar_width / 2, y0 - 38), f"{value:.2f}", font(26, bold=True), color)
        centered_text(draw, (center, bottom + 20), label, font(34, bold=True), INK)

    legend_x = 780
    legend_y = 154
    for index, (name, _values, color) in enumerate(series):
        x = legend_x + index * 320
        draw.rounded_rectangle((x, legend_y, x + 34, legend_y + 24), radius=4, fill=color)
        draw.text((x + 46, legend_y - 3), name, font=font(24), fill=INK)
    save(image, "grafik_bitrate_hls.png")


def chart_ping():
    ping = json.loads((HASIL / "ping_normal.json").read_text())
    rtts = ping["rtt_ms"]
    width, height = 1800, 980
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    left, top, right, bottom = 160, 190, 1700, 820
    ymax = max(180, int(math.ceil(max(rtts) / 25) * 25))
    ymin = 0

    draw.text((left, 55), "Variasi RTT Ping ke 1.1.1.1 (20 Paket)", font=font(42, bold=True), fill=NAVY)
    draw.text(
        (left, 112),
        f"Rata-rata {ping['rata_ms']:.2f} ms  |  min {ping['min_ms']:.2f} ms  |  maks {ping['max_ms']:.2f} ms  |  estimasi jitter {ping['jitter_estimasi_ms']:.2f} ms  |  loss {ping['packet_loss_persen']:.0f}%",
        font=font(25),
        fill=MUTED,
    )

    def xpos(index):
        if len(rtts) == 1:
            return (left + right) / 2
        return left + (right - left) * index / (len(rtts) - 1)

    def ypos(value):
        return bottom - (value - ymin) / (ymax - ymin) * (bottom - top)

    for tick in range(0, ymax + 1, 30):
        y = ypos(tick)
        draw.line((left, y, right, y), fill=GRID, width=2)
        right_text(draw, (left - 18, y - 16), str(tick), font(24), MUTED)
    draw.line((left, bottom, right, bottom), fill=AXIS, width=3)
    draw.line((left, top, left, bottom), fill=AXIS, width=3)
    draw.text((left, 155), "RTT (ms)", font=font(24, bold=True), fill=MUTED)

    mean_y = ypos(ping["rata_ms"])
    dashed_line(draw, (left, mean_y, right, mean_y), RED, width=3, dash=18, gap=12)
    draw.rounded_rectangle((left + 18, top + 16, left + 335, top + 62), radius=8, fill=(255, 248, 246))
    draw.text((left + 32, top + 23), f"rata-rata {ping['rata_ms']:.2f} ms", font=font(25, bold=True), fill=RED)

    points = [(xpos(i), ypos(value)) for i, value in enumerate(rtts)]
    draw.line(points, fill=BLUE, width=4)
    for x, y in points:
        draw.ellipse((x - 8, y - 8, x + 8, y + 8), fill=BLUE, outline=BG, width=2)

    for index in [0, 4, 9, 14, len(rtts) - 1]:
        if 0 <= index < len(rtts):
            draw.text((xpos(index) - 12, bottom + 18), str(index + 1), font=font(23), fill=MUTED)
    centered_text(draw, ((left + right) / 2, bottom + 58), "Urutan paket RTT yang diterima", font(26, bold=True), INK)
    save(image, "grafik_ping_rtt.png")


def chart_benchmark():
    data = json.loads((HASIL / "benchmark_ringkasan.json").read_text())
    normal = data["normal"]
    terbatas = data["terbatas"]

    width, height = 1800, 1000
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    draw.text((90, 55), "Kinerja Unduh Segmen 360p: Normal vs Bandwidth Terbatas", font=font(42, bold=True), fill=NAVY)

    panels = [
        {
            "x0": 110,
            "x1": 870,
            "title": "Throughput agregat (Mbps)",
            "labels": ["Normal", "Terbatas"],
            "values": [normal["throughput_agregat_360p_mbps"], terbatas["throughput_agregat_360p_mbps"]],
            "colors": [BLUE, ORANGE],
            "ymax": 240,
            "unit": "Mbps",
            "decimals": 2,
        },
        {
            "x0": 980,
            "x1": 1700,
            "title": "Waktu unduh 10 segmen (detik)",
            "labels": ["Normal", "Terbatas", "Durasi media"],
            "values": [
                normal["total_waktu_unduh_360p_s"],
                terbatas["total_waktu_unduh_360p_s"],
                normal["total_durasi_media_360p_s"],
            ],
            "colors": [BLUE, ORANGE, GRAY],
            "ymax": 70,
            "unit": "detik",
            "decimals": 2,
        },
    ]
    top, bottom = 230, 830
    for panel in panels:
        x0, x1 = panel["x0"], panel["x1"]
        draw.text((x0, 155), panel["title"], font=font(30, bold=True), fill=INK)
        ymax = panel["ymax"]

        def ypos(value, _top=top, _bottom=bottom, _ymax=ymax):
            return _bottom - value / _ymax * (_bottom - _top)

        for tick in range(0, ymax + 1, max(1, ymax // 5)):
            y = ypos(tick)
            draw.line((x0, y, x1, y), fill=GRID, width=2)
            right_text(draw, (x0 - 14, y - 16), str(tick), font(23), MUTED)
        draw.line((x0, bottom, x1, bottom), fill=AXIS, width=3)
        draw.line((x0, top, x0, bottom), fill=AXIS, width=3)

        count = len(panel["values"])
        slot = (x1 - x0) / count
        bar_width = min(150, slot * 0.56)
        for i, (label, value, color) in enumerate(zip(panel["labels"], panel["values"], panel["colors"])):
            center = x0 + slot * (i + 0.5)
            y0 = ypos(value)
            draw.rounded_rectangle((center - bar_width / 2, y0, center + bar_width / 2, bottom), radius=7, fill=color)
            if value == 0:
                label_text = "0"
            elif value < 1:
                label_text = f"{value:.3f}"
            else:
                label_text = f"{value:.{panel['decimals']}f}"
            centered_text(draw, (center, max(top - 35, y0 - 42)), label_text, font(27, bold=True), INK)
            centered_text(draw, (center, bottom + 18), label, font(25, bold=True), INK)
    draw.text(
        (110, 925),
        "Catatan: pengujian normal memakai loopback lokal; batas 1 Mbps pada server throttle berlaku per respons.",
        font=font(23),
        fill=MUTED,
    )
    save(image, "grafik_benchmark_segmen.png")


def chart_progress():
    normal_runs = json.loads((HASIL / "vlc_normal_runs.json").read_text())
    limited_runs = json.loads((HASIL / "vlc_terbatas_runs.json").read_text())
    normal = normal_runs[0]
    limited = limited_runs[0]

    width, height = 1800, 1050
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    left, top, right, bottom = 160, 200, 1680, 860
    xmax = 16.0
    ymax = 16.0

    if limited["plateau_stall"]:
        first = limited["plateau_stall"][0]
        start = first["mulai_t"]
        end = start + first["durasi_s"]
        x0 = left + start / xmax * (right - left)
        x1 = left + min(end, xmax) / xmax * (right - left)
        overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        odraw.rectangle((x0, top, x1, bottom), fill=(230, 126, 34, 45))
        image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(image)

    draw.text((left, 55), "Progres Waktu Putar VLC terhadap Waktu Dinding", font=font(42, bold=True), fill=NAVY)
    draw.text(
        (left, 115),
        "Sampel get_time setiap 0,5 detik; garis datar pada kondisi terbatas menunjukkan pemutaran tertahan",
        font=font(25),
        fill=MUTED,
    )

    def xpos(value):
        return left + min(value, xmax) / xmax * (right - left)

    def ypos(value):
        return bottom - min(value, ymax) / ymax * (bottom - top)

    for tick in range(0, 17, 2):
        x = xpos(tick)
        y = ypos(tick)
        draw.line((x, top, x, bottom), fill=GRID, width=2)
        draw.line((left, y, right, y), fill=GRID, width=2)
        draw.text((x - 8, bottom + 16), str(tick), font=font(23), fill=MUTED)
        right_text(draw, (left - 16, y - 15), str(tick), font(23), MUTED)
    draw.line((left, bottom, right, bottom), fill=AXIS, width=3)
    draw.line((left, top, left, bottom), fill=AXIS, width=3)
    draw.text((left, 158), "Waktu putar (detik)", font=font(24, bold=True), fill=MUTED)
    centered_text(draw, ((left + right) / 2, bottom + 62), "Waktu dinding sejak perintah Play (detik)", font(26, bold=True), INK)

    dashed_line(draw, (left, bottom, right, top), GRAY, width=2, dash=16, gap=12)
    draw.text((xpos(12.8), ypos(13.9)), "acuan ideal", font=font(23), fill=MUTED)

    def plot_run(run, color):
        points = [
            (xpos(sample["t"]), ypos(sample["playback_s"]))
            for sample in run["progres_pemutaran"]
            if sample.get("playback_s") is not None
        ]
        draw.line(points, fill=color, width=5)
        for x, y in points:
            draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=color)

    plot_run(normal, BLUE)
    plot_run(limited, ORANGE)

    legend_y = 158
    draw.line((1030, legend_y + 14, 1090, legend_y + 14), fill=BLUE, width=6)
    draw.text((1105, legend_y - 2), "Normal", font=font(26), fill=INK)
    draw.line((1260, legend_y + 14, 1320, legend_y + 14), fill=ORANGE, width=6)
    draw.text((1335, legend_y - 2), "Terbatas", font=font(26), fill=INK)

    if limited["plateau_stall"]:
        first = limited["plateau_stall"][0]
        center_x = xpos(min(11.4, xmax))
        center_y = ypos(first["playback_s"] + 1.15)
        draw.text((center_x - 130, center_y), f"stall {first['durasi_s']:.2f} s", font=font(27, bold=True), fill=RED)
    draw.text((xpos(13.0), ypos(2.0)), f"lag akhir normal {normal['lag_akhir_s']:.2f} s", font=font(24, bold=True), fill=BLUE)
    draw.text((xpos(10.7), ypos(1.0)), f"lag akhir terbatas {limited['lag_akhir_s']:.2f} s", font=font(24, bold=True), fill=ORANGE)
    save(image, "grafik_progres_pemutaran.png")


def chart_segments():
    hls = json.loads((HASIL / "analisis_hls.json").read_text())["varian"][0]
    rows = hls["segmen"]
    width, height = 1800, 1000
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    left, top, right, bottom = 160, 195, 1700, 835
    ymax = 10.0
    draw.text((left, 55), "Durasi Tiap Segmen HLS dan Rentang Rekomendasi", font=font(42, bold=True), fill=NAVY)
    draw.text(
        (left, 112),
        "Pola durasi identik pada 360p, 480p, dan 720p; segmen di atas 6 detik menghambat adaptasi ABR",
        font=font(25),
        fill=MUTED,
    )

    def ypos(value):
        return bottom - value / ymax * (bottom - top)

    # Rentang rekomendasi 4-6 detik
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.rectangle((left, ypos(6), right, ypos(4)), fill=(46, 139, 87, 35))
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(image)

    for tick in range(0, 11, 2):
        y = ypos(tick)
        draw.line((left, y, right, y), fill=GRID, width=2)
        right_text(draw, (left - 16, y - 15), str(tick), font(23), MUTED)
    draw.line((left, ypos(6), right, ypos(6)), fill=RED, width=3)
    draw.text((right - 245, ypos(6) - 38), "target 6 detik", font=font(24, bold=True), fill=RED)
    draw.rounded_rectangle((1130, 156, 1172, 182), radius=4, fill=(214, 234, 223))
    draw.text((1184, 154), "area rekomendasi 4–6 detik", font=font(24, bold=True), fill=GREEN)
    draw.line((left, bottom, right, bottom), fill=AXIS, width=3)
    draw.line((left, top, left, bottom), fill=AXIS, width=3)
    draw.text((left, 158), "Durasi (detik)", font=font(24, bold=True), fill=MUTED)

    slot = (right - left) / len(rows)
    bar_width = slot * 0.58
    for i, row in enumerate(rows):
        center = left + slot * (i + 0.5)
        value = row["durasi_s"]
        color = ORANGE if value > 6.0 else BLUE
        y0 = ypos(value)
        draw.rounded_rectangle((center - bar_width / 2, y0, center + bar_width / 2, bottom), radius=6, fill=color)
        centered_text(draw, (center, y0 - 37), f"{value:.2f}", font(24, bold=True), INK)
        centered_text(draw, (center, bottom + 18), str(i), font(24), INK)
    centered_text(draw, ((left + right) / 2, bottom + 62), "Indeks segmen (seg_000 sampai seg_009)", font(26, bold=True), INK)
    save(image, "grafik_durasi_segmen.png")


def main():
    HASIL.mkdir(exist_ok=True)
    chart_struktur()
    chart_bitrate()
    chart_ping()
    chart_benchmark()
    chart_progress()
    chart_segments()


if __name__ == "__main__":
    main()
