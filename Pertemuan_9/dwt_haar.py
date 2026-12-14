import numpy as np
import matplotlib.pyplot as plt
import pywt
from scipy.io import wavfile
from pathlib import Path

# Menentukan lokasi folder
folder = Path(__file__).resolve().parent
folder_hasil = folder / "hasil"
folder_hasil.mkdir(exist_ok=True)

# Membaca file audio
sample_rate, audio = wavfile.read(
    folder / "input_audio.wav"
)

# Mengubah stereo menjadi mono
if audio.ndim > 1:
    audio = audio.astype(float).mean(axis=1)

audio = audio.astype(float)

# Mengambil segmen audio selama 2 detik
jumlah_sampel = min(
    len(audio),
    sample_rate * 2
)

audio = audio[:jumlah_sampel]

# Normalisasi sinyal
if np.max(np.abs(audio)) > 0:
    audio = audio / np.max(np.abs(audio))

print("Audio berhasil dibaca")
print("Sample Rate:", sample_rate, "Hz")
print("Jumlah Sampel:", len(audio))

# Melakukan DWT Haar
approximation, detail = pywt.dwt(
    audio,
    "haar"
)

print("\nHASIL DWT HAAR")

print(
    "Jumlah Approximation:",
    len(approximation)
)

print(
    "Jumlah Detail:",
    len(detail)
)

# Rekonstruksi menggunakan IDWT
rekonstruksi = pywt.idwt(
    approximation,
    detail,
    "haar"
)

# Menyesuaikan panjang sinyal
rekonstruksi = rekonstruksi[:len(audio)]

print(
    "Jumlah Sampel Rekonstruksi:",
    len(rekonstruksi)
)

# Menentukan nilai threshold
ambang = 0.1 * np.max(
    np.abs(detail)
)

# Melakukan thresholding
detail_threshold = pywt.threshold(
    detail,
    ambang,
    mode="soft"
)

# Rekonstruksi setelah thresholding
rekonstruksi_threshold = pywt.idwt(
    approximation,
    detail_threshold,
    "haar"
)

rekonstruksi_threshold = (
    rekonstruksi_threshold[:len(audio)]
)

print("Threshold Detail:", ambang)

# Membuat visualisasi
plt.figure(figsize=(12, 10))

plt.subplot(5, 1, 1)
plt.plot(audio)
plt.title("Sinyal Audio Asli")
plt.grid(True)

plt.subplot(5, 1, 2)
plt.plot(approximation)
plt.title("Komponen Approximation")
plt.grid(True)

plt.subplot(5, 1, 3)
plt.plot(detail)
plt.title("Komponen Detail")
plt.grid(True)

plt.subplot(5, 1, 4)
plt.plot(rekonstruksi)
plt.title("Rekonstruksi IDWT")
plt.grid(True)

plt.subplot(5, 1, 5)
plt.plot(rekonstruksi_threshold)
plt.title("Rekonstruksi Setelah Thresholding")
plt.grid(True)

plt.tight_layout()

# Menyimpan grafik
plt.savefig(
    folder_hasil / "dwt_haar_audio.png"
)

plt.show()

print("Proses DWT Haar berhasil diselesaikan!")
