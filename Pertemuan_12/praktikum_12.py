#!/usr/bin/env python3
"""Praktikum Sistem Multimedia Pertemuan 12 — pengukuran QoS dan ABR.

Script ini menjalankan pengujian yang dapat direproduksi:

1. Analisis master playlist dan playlist varian HLS.
2. Pengukuran latency/jitter dengan ping (kondisi jaringan normal).
3. Benchmark unduh seluruh segmen 360p dan satu segmen 720p pada kondisi
   jaringan normal dan bandwidth terbatas (1 Mbps per respons).
4. Pemutaran HLS memakai VLC headless selama 15 detik untuk setiap kondisi,
   masing-masing tiga kali. Statistik VLC dan posisi waktu putar direkam.

Jalankan dari folder Pertemuan_12:

    python praktikum_12.py

Kebutuhan: Python 3, VLC (cvlc), dan perintah ping. Hasil disimpan di hasil/.
"""

from __future__ import annotations

import csv
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
HLS_DIR = BASE / "hls_input"
HASIL_DIR = BASE / "hasil"
LOG_DIR = HASIL_DIR / "log"

HOST = "127.0.0.1"
HTTP_PORT = 8000
VLC_RC_PORT = 4212
MEASURE_SECONDS = 15.0
SAMPLE_INTERVAL = 0.5
VLC_RUNS = 3

VARIANTS = {
    "360p": (640, 360),
    "480p": (854, 480),
    "720p": (1280, 720),
}

VLC_STAT_KEYS = {
    "input bytes read": "input_bytes_kib",
    "input bitrate": "input_bitrate_kbps",
    "demux bytes read": "demux_kib",
    "demux bitrate": "demux_kbps",
    "demux corrupted": "demux_corrupted",
    "discontinuities": "discontinuities",
    "video decoded": "video_decoded",
    "frames displayed": "frames_displayed",
    "frames lost": "frames_lost",
    "audio decoded": "audio_decoded",
    "buffers played": "audio_played",
    "buffers lost": "audio_lost",
}


def log(message: str) -> None:
    print(f"[P12] {message}", flush=True)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_json(path: Path):
    return json.loads(path.read_text())


def wait_port(port: int, opened: bool, timeout: float = 6.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((HOST, port), timeout=0.25):
                if opened:
                    return True
        except OSError:
            if not opened:
                return True
        time.sleep(0.1)
    return False


def start_http_server(condition: str, log_path: Path) -> subprocess.Popen:
    """Jalankan server normal atau server throttle dari hls_input."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if condition == "normal":
        args = [sys.executable, "-u", "-m", "http.server", str(HTTP_PORT)]
    elif condition == "terbatas":
        args = [sys.executable, "-u", "throttle_server.py"]
    else:
        raise ValueError(condition)

    output = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        args,
        cwd=str(HLS_DIR),
        stdout=output,
        stderr=subprocess.STDOUT,
    )
    proc._log_handle = output  # type: ignore[attr-defined]
    if not wait_port(HTTP_PORT, opened=True):
        stop_process(proc)
        raise RuntimeError(f"Server {condition} gagal aktif di port {HTTP_PORT}")
    return proc


def stop_process(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
    handle = getattr(proc, "_log_handle", None)
    if handle:
        handle.flush()
        handle.close()


class VlcRC:
    """Klien sederhana untuk remote control VLC melalui TCP."""

    def __init__(self, port: int):
        self.sock = socket.create_connection((HOST, port), timeout=3)
        self.sock.settimeout(0.12)
        self._read_available()

    def _read_available(self) -> str:
        chunks = []
        while True:
            try:
                data = self.sock.recv(65536)
            except socket.timeout:
                break
            if not data:
                break
            chunks.append(data)
        return b"".join(chunks).decode("utf-8", errors="replace")

    def command(self, command: str, pause: float = 0.04) -> str:
        self.sock.sendall((command + "\n").encode("utf-8"))
        time.sleep(pause)
        return self._read_available()

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def start_vlc(log_path: Path) -> tuple[subprocess.Popen, VlcRC]:
    vlc_bin = shutil.which("cvlc") or shutil.which("vlc")
    if not vlc_bin:
        raise RuntimeError("VLC tidak ditemukan. Pasang paket vlc terlebih dahulu.")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    output = open(log_path, "w", encoding="utf-8")
    args = [
        vlc_bin,
        "-I",
        "rc",
        "--rc-host",
        f"{HOST}:{VLC_RC_PORT}",
        "--vout=dummy",
        "--aout=dummy",
        "--no-video-title-show",
        "-vv",
    ]
    proc = subprocess.Popen(
        args,
        cwd=str(BASE),
        stdin=subprocess.PIPE,
        stdout=output,
        stderr=subprocess.STDOUT,
    )
    proc._log_handle = output  # type: ignore[attr-defined]
    deadline = time.monotonic() + 6
    last_error = None
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            break
        try:
            return proc, VlcRC(VLC_RC_PORT)
        except OSError as exc:
            last_error = exc
            time.sleep(0.15)
    stop_process(proc)
    raise RuntimeError(f"Remote control VLC gagal terhubung: {last_error}")


def parse_vlc_stats(text: str) -> dict:
    result = {}
    for line in text.splitlines():
        match = re.match(r"\|\s*(.+?)\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*(\S*)", line)
        if not match:
            continue
        label, number, _unit = match.groups()
        key = VLC_STAT_KEYS.get(label.strip().lower())
        if key:
            value = float(number)
            result[key] = int(value) if value.is_integer() else value
    return result


def parse_requests(text: str) -> list[dict]:
    requests = []
    pattern = re.compile(
        r'\[(\d{2}/\w{3}/\d{4} \d{2}:\d{2}:\d{2})\] "([A-Z]+) ([^ ]+) HTTP/[0-9.]+" (\d{3})'
    )
    for match in pattern.finditer(text):
        stamp, method, path, status = match.groups()
        if path == "/health":
            continue
        requests.append(
            {
                "timestamp": stamp,
                "method": method,
                "path": path,
                "status": int(status),
            }
        )
    if requests:
        t0 = datetime.strptime(requests[0]["timestamp"], "%d/%b/%Y %H:%M:%S")
        for req in requests:
            dt = datetime.strptime(req["timestamp"], "%d/%b/%Y %H:%M:%S")
            req["t_s"] = int((dt - t0).total_seconds())
    return requests


def resolution_label(width: int, height: int) -> str:
    # Decoder H.264 membulatkan tinggi 360 ke 368 pada beberapa perangkat.
    if height in (360, 368) and abs(width - 640) <= 8:
        return "360p"
    if height == 480 and abs(width - 854) <= 8:
        return "480p"
    if height == 720 and abs(width - 1280) <= 8:
        return "720p"
    return f"{width}x{height}"


def analyze_playback(log_text: str, requests: list[dict]) -> dict:
    resolutions = []
    for width, height in re.findall(r"Reinit context to (\d+)x(\d+)", log_text):
        label = resolution_label(int(width), int(height))
        if not resolutions or resolutions[-1] != label:
            resolutions.append(label)

    variants_requested = []
    for req in requests:
        match = re.search(r"/hls_(360p|480p|720p)/", req["path"])
        if match and (not variants_requested or variants_requested[-1] != match.group(1)):
            variants_requested.append(match.group(1))

    first_variant_time = None
    switch_to_720 = None
    for req in requests:
        match = re.search(r"/hls_(360p|480p|720p)/", req["path"])
        if not match:
            continue
        if first_variant_time is None:
            first_variant_time = req.get("t_s", 0)
        if match.group(1) == "720p" and switch_to_720 is None:
            switch_to_720 = req.get("t_s", 0)
    return {
        "resolusi_teramati": resolutions,
        "varian_diminta": variants_requested,
        "waktu_permintaan_720p_s": switch_to_720,
    }


def analyze_progress(samples: list[dict]) -> dict:
    """Deteksi plateau get_time sebagai indikasi buffering/stall."""
    positive = [s for s in samples if s.get("playback_s") is not None and s["playback_s"] > 0]
    plateaus = []
    if positive:
        current = positive[0]["playback_s"]
        start_t = positive[0]["t"]
        last_t = start_t
        for sample in positive[1:]:
            value = sample["playback_s"]
            if value == current:
                last_t = sample["t"]
            else:
                duration = round(last_t - start_t, 3)
                if duration >= 1.5:
                    plateaus.append({"playback_s": current, "mulai_t": start_t, "durasi_s": duration})
                current = value
                start_t = sample["t"]
                last_t = start_t
        duration = round(last_t - start_t, 3)
        if duration >= 1.5:
            plateaus.append({"playback_s": current, "mulai_t": start_t, "durasi_s": duration})

    final = samples[-1] if samples else {}
    playback_final = final.get("playback_s")
    wall_final = final.get("t", 0)
    lag = None if playback_final is None else round(wall_final - playback_final, 3)
    return {
        "lag_akhir_s": lag,
        "plateau_stall": plateaus,
        "jumlah_stall": len(plateaus),
        "total_durasi_stall_s": round(sum(p["durasi_s"] for p in plateaus), 3),
        "stall_terlama_s": max((p["durasi_s"] for p in plateaus), default=0.0),
    }


def run_vlc_once(condition: str, run_index: int) -> dict:
    server_log = LOG_DIR / f"server_vlc_{condition}_run{run_index}.log"
    vlc_log = LOG_DIR / f"vlc_{condition}_run{run_index}.log"
    server = start_http_server(condition, server_log)
    vlc_proc = None
    rc = None
    try:
        vlc_proc, rc = start_vlc(vlc_log)
        t0 = time.monotonic()
        rc.command(f"add http://{HOST}:{HTTP_PORT}/master.m3u8")

        samples = []
        next_time = t0 + SAMPLE_INTERVAL
        while True:
            now = time.monotonic()
            if now - t0 >= MEASURE_SECONDS:
                break
            if next_time > now:
                time.sleep(next_time - now)
            wall = time.monotonic() - t0
            response = rc.command("get_time")
            number_match = re.search(r"(\d+)", response.split(">")[0])
            playback = int(number_match.group(1)) if number_match else None
            samples.append({"t": round(wall, 3), "playback_s": playback})
            next_time += SAMPLE_INTERVAL

        stats_text = rc.command("stats", pause=0.12)
        final_response = rc.command("get_time")
        final_match = re.search(r"(\d+)", final_response.split(">")[0])
        final_wall = round(time.monotonic() - t0, 3)
        if final_match:
            samples.append({"t": final_wall, "playback_s": int(final_match.group(1))})
        stats = parse_vlc_stats(stats_text)
    finally:
        if rc is not None:
            try:
                rc.command("quit", pause=0.05)
            except OSError:
                pass
            rc.close()
        if vlc_proc is not None:
            try:
                vlc_proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                pass
            stop_process(vlc_proc)
        stop_process(server)
        wait_port(HTTP_PORT, opened=False, timeout=3)

    log_text = vlc_log.read_text(encoding="utf-8", errors="replace")
    server_text = server_log.read_text(encoding="utf-8", errors="replace")
    requests = parse_requests(server_text)
    playback_info = analyze_playback(log_text, requests)
    progress_info = analyze_progress(samples)
    return {
        "kondisi": condition,
        "run": run_index,
        "durasi_pengukuran_s": MEASURE_SECONDS,
        "statistik_vlc": stats,
        "progres_pemutaran": samples,
        "lag_akhir_s": progress_info["lag_akhir_s"],
        "plateau_stall": progress_info["plateau_stall"],
        "jumlah_stall": progress_info["jumlah_stall"],
        "total_durasi_stall_s": progress_info["total_durasi_stall_s"],
        "stall_terlama_s": progress_info["stall_terlama_s"],
        "permintaan_http": requests,
        **playback_info,
        "log_server": str(server_log.relative_to(BASE)),
        "log_vlc": str(vlc_log.relative_to(BASE)),
    }


def http_get(connection: http.client.HTTPConnection, path: str) -> dict:
    t0 = time.perf_counter()
    connection.request("GET", path, headers={"Connection": "close"})
    response = connection.getresponse()
    t_headers = time.perf_counter()
    body = response.read()
    t_end = time.perf_counter()
    status = response.status
    connection.close()
    return {
        "path": path,
        "status": status,
        "bytes": len(body),
        "ttfb_ms": round((t_headers - t0) * 1000, 3),
        "total_ms": round((t_end - t0) * 1000, 3),
        "body_ms": round((t_end - t_headers) * 1000, 3),
    }


def parse_segment_durations() -> dict[str, float]:
    durations = {}
    for variant in VARIANTS:
        text = (HLS_DIR / f"hls_{variant}" / "playlist.m3u8").read_text(encoding="utf-8")
        for duration, name in re.findall(r"#EXTINF:([0-9.]+),\s*\n([^\n#]+)", text):
            durations[name.strip()] = float(duration)
    return durations


def benchmark_condition(condition: str) -> dict:
    segment_duration = parse_segment_durations()
    log_path = LOG_DIR / f"server_benchmark_{condition}.log"
    server = start_http_server(condition, log_path)
    rows = []
    try:
        for path in ["/master.m3u8", "/hls_360p/playlist.m3u8"]:
            conn = http.client.HTTPConnection(HOST, HTTP_PORT, timeout=180)
            rows.append(http_get(conn, path))
        for index in range(10):
            path = f"/hls_360p/seg_{index:03d}.ts"
            conn = http.client.HTTPConnection(HOST, HTTP_PORT, timeout=180)
            row = http_get(conn, path)
            row["media_duration_s"] = segment_duration[Path(path).name]
            row["throughput_mbps"] = round(row["bytes"] * 8 / (row["total_ms"] / 1000) / 1_000_000, 4)
            row["rasio_unduh_media"] = round((row["total_ms"] / 1000) / row["media_duration_s"], 4)
            rows.append(row)
        conn = http.client.HTTPConnection(HOST, HTTP_PORT, timeout=180)
        single_720p = http_get(conn, "/hls_720p/seg_001.ts")
        single_720p["media_duration_s"] = segment_duration["seg_001.ts"]
        single_720p["throughput_mbps"] = round(
            single_720p["bytes"] * 8 / (single_720p["total_ms"] / 1000) / 1_000_000, 4
        )
        single_720p["rasio_unduh_media"] = round(
            (single_720p["total_ms"] / 1000) / single_720p["media_duration_s"], 4
        )
    finally:
        stop_process(server)
        wait_port(HTTP_PORT, opened=False, timeout=3)

    full = [r for r in rows if "/seg_" in r["path"]]
    latency = [r["ttfb_ms"] for r in full]
    jitter_ms = (
        sum(abs(latency[i] - latency[i - 1]) for i in range(1, len(latency))) / (len(latency) - 1)
        if len(latency) > 1
        else 0.0
    )
    total_bytes = sum(r["bytes"] for r in full)
    total_seconds = sum(r["total_ms"] for r in full) / 1000
    media_seconds = sum(r["media_duration_s"] for r in full)
    summary = {
        "kondisi": condition,
        "jumlah_segmen_360p": len(full),
        "total_byte_360p": total_bytes,
        "total_waktu_unduh_360p_s": round(total_seconds, 3),
        "total_durasi_media_360p_s": round(media_seconds, 3),
        "throughput_agregat_360p_mbps": round(total_bytes * 8 / total_seconds / 1_000_000, 4),
        "rasio_total_unduh_media": round(total_seconds / media_seconds, 4),
        "ttfb_rata_ms": round(sum(latency) / len(latency), 3),
        "ttfb_min_ms": min(latency),
        "ttfb_max_ms": max(latency),
        "jitter_ttfb_ms": round(jitter_ms, 3),
        "rata_throughput_per_segmen_mbps": round(
            sum(r["throughput_mbps"] for r in full) / len(full), 4
        ),
        "rasio_terburuk_unduh_media": max(r["rasio_unduh_media"] for r in full),
        "uji_720p_seg_001": single_720p,
    }
    return {"ringkasan": summary, "permintaan": rows}


def ping_measurement() -> dict:
    command = [shutil.which("ping") or "ping", "-c", "20", "-W", "2", "1.1.1.1"]
    started = time.monotonic()
    proc = subprocess.run(command, capture_output=True, text=True, timeout=45)
    output = proc.stdout + proc.stderr
    rtts = [
        float(match)
        for match in re.findall(r"time[=<]([0-9]+(?:\.[0-9]+)?)\s*ms", output)
    ]
    if not rtts:
        raise RuntimeError("Hasil ping tidak dapat diparsing:\n" + output)
    transmitted_match = re.search(r"(\d+) packets transmitted, (\d+) received", output)
    loss_match = re.search(r"([0-9.]+)% packet loss", output)
    summary_match = re.search(
        r"rtt min/avg/max/mdev = ([0-9.]+)/([0-9.]+)/([0-9.]+)/([0-9.]+) ms", output
    )
    jitter = sum(abs(rtts[i] - rtts[i - 1]) for i in range(1, len(rtts))) / (len(rtts) - 1)
    if summary_match:
        min_ms, avg_ms, max_ms, mdev_ms = (float(value) for value in summary_match.groups())
    else:
        min_ms, avg_ms, max_ms, mdev_ms = min(rtts), sum(rtts) / len(rtts), max(rtts), None
    return {
        "target": "1.1.1.1",
        "perintah": " ".join(command),
        "waktu_pengukuran_detik": round(time.monotonic() - started, 2),
        "paket_dikirim": int(transmitted_match.group(1)) if transmitted_match else None,
        "paket_diterima": int(transmitted_match.group(2)) if transmitted_match else None,
        "packet_loss_persen": float(loss_match.group(1)) if loss_match else None,
        "rtt_ms": rtts,
        "n": len(rtts),
        "min_ms": round(min_ms, 3),
        "max_ms": round(max_ms, 3),
        "rata_ms": round(avg_ms, 3),
        "mdev_ms": round(mdev_ms, 3) if mdev_ms is not None else None,
        "jitter_estimasi_ms": round(jitter, 3),
        "rumus_jitter": "mean(|RTT_i - RTT_(i-1)|), i=2..n; RTT ditampilkan 0,1 ms",
        "output_ringkas": "\n".join(output.strip().splitlines()[-4:]),
    }


def analyze_hls() -> dict:
    master_text = (HLS_DIR / "master.m3u8").read_text(encoding="utf-8")
    stream_inf = re.findall(
        r"#EXT-X-STREAM-INF:BANDWIDTH=(\d+),RESOLUTION=(\d+x\d+)\s*\n([^\n#]+)",
        master_text,
    )
    variants = []
    for bandwidth, resolution, playlist_rel in stream_inf:
        playlist_path = HLS_DIR / playlist_rel.strip()
        variant_dir = playlist_path.parent
        playlist_text = playlist_path.read_text(encoding="utf-8")
        target_match = re.search(r"#EXT-X-TARGETDURATION:(\d+)", playlist_text)
        segments = re.findall(r"#EXTINF:([0-9.]+),\s*\n([^\n#]+)", playlist_text)
        seg_rows = []
        for duration, filename in segments:
            file_path = variant_dir / filename.strip()
            size = file_path.stat().st_size
            seg_rows.append(
                {
                    "file": filename.strip(),
                    "durasi_s": float(duration),
                    "ukuran_byte": size,
                    "bitrate_kbps": round(size * 8 / float(duration) / 1000, 1),
                }
            )
        total_duration = sum(row["durasi_s"] for row in seg_rows)
        total_size = sum(row["ukuran_byte"] for row in seg_rows)
        variants.append(
            {
                "varian": variant_dir.name.replace("hls_", ""),
                "resolusi_master": resolution,
                "bandwidth_master_bps": int(bandwidth),
                "playlist": playlist_rel.strip(),
                "target_duration_s": int(target_match.group(1)) if target_match else None,
                "jumlah_segmen": len(seg_rows),
                "total_durasi_s": round(total_duration, 3),
                "total_ukuran_mib": round(total_size / 1024 / 1024, 3),
                "bitrate_rata_kbps": round(total_size * 8 / total_duration / 1000, 1),
                "bitrate_puncak_kbps": max(row["bitrate_kbps"] for row in seg_rows),
                "durasi_segmen_maks_s": max(row["durasi_s"] for row in seg_rows),
                "segmen": seg_rows,
            }
        )
    return {"master": "hls_input/master.m3u8", "varian": variants}


def save_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field) for field in fields})


def summarize_vlc_runs(runs: list[dict]) -> dict:
    numeric_keys = [
        "input_bytes_kib",
        "input_bitrate_kbps",
        "demux_kib",
        "demux_kbps",
        "video_decoded",
        "frames_displayed",
        "frames_lost",
        "audio_decoded",
        "audio_played",
        "audio_lost",
    ]
    averages = {}
    for key in numeric_keys:
        values = [run["statistik_vlc"].get(key, 0) for run in runs]
        averages[key] = round(sum(values) / len(values), 2)
    for key in ["lag_akhir_s", "jumlah_stall", "total_durasi_stall_s", "stall_terlama_s"]:
        values = [run.get(key, 0) for run in runs]
        averages[key] = round(sum(values) / len(values), 2)
    return averages


def main() -> None:
    HASIL_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    if shutil.which("cvlc") is None and shutil.which("vlc") is None:
        raise SystemExit("VLC (cvlc/vlc) tidak ditemukan.")

    log("1/5 analisis struktur HLS")
    hls_info = analyze_hls()
    write_json(HASIL_DIR / "analisis_hls.json", hls_info)
    rows = []
    for variant in hls_info["varian"]:
        rows.append(
            {
                "varian": variant["varian"],
                "resolusi": variant["resolusi_master"],
                "bandwidth_master_bps": variant["bandwidth_master_bps"],
                "jumlah_segmen": variant["jumlah_segmen"],
                "total_durasi_s": variant["total_durasi_s"],
                "total_ukuran_mib": variant["total_ukuran_mib"],
                "bitrate_rata_kbps": variant["bitrate_rata_kbps"],
                "bitrate_puncak_kbps": variant["bitrate_puncak_kbps"],
                "durasi_segmen_maks_s": variant["durasi_segmen_maks_s"],
            }
        )
    save_csv(
        HASIL_DIR / "analisis_hls.csv",
        rows,
        list(rows[0].keys()),
    )
    log("    selesai: hasil/analisis_hls.csv")

    log("2/5 pengukuran ping 1.1.1.1 (20 paket)")
    ping = ping_measurement()
    write_json(HASIL_DIR / "ping_normal.json", ping)
    save_csv(
        HASIL_DIR / "ping_rtt.csv",
        [{"paket": i + 1, "rtt_ms": rtt} for i, rtt in enumerate(ping["rtt_ms"])],
        ["paket", "rtt_ms"],
    )
    log(
        f"    rata-rata {ping['rata_ms']} ms, jitter {ping['jitter_estimasi_ms']} ms, "
        f"loss {ping['packet_loss_persen']}%"
    )

    log("3/5 benchmark unduh segmen 360p + segmen 720p")
    benchmarks = {}
    for condition in ["normal", "terbatas"]:
        log(f"    kondisi {condition} ...")
        result = benchmark_condition(condition)
        benchmarks[condition] = result["ringkasan"]
        write_json(HASIL_DIR / f"benchmark_segmen_{condition}.json", result)
        segment_rows = [
            {
                "path": row["path"],
                "bytes": row["bytes"],
                "ttfb_ms": row["ttfb_ms"],
                "total_ms": row["total_ms"],
                "throughput_mbps": row.get("throughput_mbps"),
                "media_duration_s": row.get("media_duration_s"),
                "rasio_unduh_media": row.get("rasio_unduh_media"),
            }
            for row in result["permintaan"]
        ]
        save_csv(
            HASIL_DIR / f"benchmark_segmen_{condition}.csv",
            segment_rows,
            list(segment_rows[0].keys()),
        )
        s = result["ringkasan"]
        log(
            f"    throughput 360p {s['throughput_agregat_360p_mbps']} Mbps; "
            f"unduh total {s['total_waktu_unduh_360p_s']} s untuk media "
            f"{s['total_durasi_media_360p_s']} s; 720p seg_001 "
            f"{s['uji_720p_seg_001']['total_ms'] / 1000:.2f} s"
        )
    write_json(HASIL_DIR / "benchmark_ringkasan.json", benchmarks)

    log("4/5 pemutaran VLC 3x15 detik per kondisi")
    all_runs = {"normal": [], "terbatas": []}
    for condition in ["normal", "terbatas"]:
        for run_index in range(1, VLC_RUNS + 1):
            log(f"    VLC {condition} run {run_index} ...")
            run = run_vlc_once(condition, run_index)
            all_runs[condition].append(run)
            log(
                f"    demux {run['statistik_vlc'].get('demux_kib')} KiB, "
                f"demux bitrate {run['statistik_vlc'].get('demux_kbps')} kb/s, "
                f"resolusi {run['resolusi_teramati']}, lag akhir {run['lag_akhir_s']} s, "
                f"stall {run['total_durasi_stall_s']} s"
            )
        write_json(HASIL_DIR / f"vlc_{condition}_runs.json", all_runs[condition])

    write_json(HASIL_DIR / "vlc_semua_runs.json", all_runs)

    vlc_summary = {
        condition: summarize_vlc_runs(runs) for condition, runs in all_runs.items()
    }
    write_json(HASIL_DIR / "vlc_ringkasan.json", vlc_summary)

    log("5/5 rekap tabel QoS")
    table_rows = []
    for condition in ["normal", "terbatas"]:
        benchmark = benchmarks[condition]
        vlc_avg = vlc_summary[condition]
        ping_row = ping if condition == "normal" else None
        table_rows.append(
            {
                "kondisi": condition,
                "ping_latency_rata_ms": ping_row["rata_ms"] if ping_row else "",
                "ping_jitter_ms": ping_row["jitter_estimasi_ms"] if ping_row else "",
                "ping_packet_loss_persen": ping_row["packet_loss_persen"] if ping_row else "",
                "hls_ttfb_rata_ms": benchmark["ttfb_rata_ms"],
                "hls_ttfb_jitter_ms": benchmark["jitter_ttfb_ms"],
                "throughput_segmen_360p_mbps": benchmark["throughput_agregat_360p_mbps"],
                "waktu_unduh_360p_s": benchmark["total_waktu_unduh_360p_s"],
                "rasio_unduh_media_360p": benchmark["rasio_total_unduh_media"],
                "vlc_demux_kib": vlc_avg["demux_kib"],
                "vlc_demux_bitrate_kbps": vlc_avg["demux_kbps"],
                "vlc_frames_lost": vlc_avg["frames_lost"],
                "vlc_audio_lost": vlc_avg["audio_lost"],
                "vlc_lag_akhir_s": vlc_avg["lag_akhir_s"],
                "vlc_stall_total_s": vlc_avg["total_durasi_stall_s"],
                "vlc_stall_terlama_s": vlc_avg["stall_terlama_s"],
            }
        )
    save_csv(HASIL_DIR / "tabel_qos.csv", table_rows, list(table_rows[0].keys()))
    write_json(HASIL_DIR / "tabel_qos.json", table_rows)
    log("Selesai. Hasil utama: hasil/tabel_qos.csv, hasil/vlc_ringkasan.json")


if __name__ == "__main__":
    main()
