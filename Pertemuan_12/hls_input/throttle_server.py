"""Server HLS lokal dengan simulasi pembatasan bandwidth per respons.

Sesuai modul Praktikum Sistem Multimedia Pertemuan 12. Jalankan dari folder
hls_input:

    python throttle_server.py

Batas 1 Mbps berlaku untuk setiap respons/koneksi, bukan batas agregat semua
koneksi yang dibuka pemutar.
"""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import time

LIMIT_MBPS = 1
LIMIT_BYTES_PER_SECOND = LIMIT_MBPS * 1_000_000 / 8
CHUNK_SIZE = 16 * 1024


class ThrottleHandler(SimpleHTTPRequestHandler):
    def copyfile(self, source, outputfile):
        while True:
            start_time = time.monotonic()

            chunk = source.read(CHUNK_SIZE)

            if not chunk:
                break

            outputfile.write(chunk)
            outputfile.flush()

            elapsed = time.monotonic() - start_time
            expected_time = len(chunk) / LIMIT_BYTES_PER_SECOND
            delay = expected_time - elapsed

            if delay > 0:
                time.sleep(delay)


server = ThreadingHTTPServer(("0.0.0.0", 8000), ThrottleHandler)

print("Server throttling aktif!")
print(f"Batas bandwidth: {LIMIT_MBPS} Mbps")
print("Alamat: http://127.0.0.1:8000")

server.serve_forever()
