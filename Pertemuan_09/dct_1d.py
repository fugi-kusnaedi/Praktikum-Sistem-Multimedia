import numpy as np
import matplotlib.pyplot as plt
from scipy.io import wavfile
from scipy.fftpack import dct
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

# Melakukan DCT 1D
koefisien = dct(
    audio,
    type=2,
    norm="ortho"
)

# Menghitung energi koefisien
energi = koefisien ** 2

# Menghitung energi total
total_energi = np.sum(energi)

# Menghitung energi kumulatif
energi_kumulatif = (
    np.cumsum(energi) / total_energi
)

print("\nHASIL DCT 1D")
print("Jumlah Koefisien:", len(koefisien))

# Membuat grafik
plt.figure(figsize=(12, 8))

# Grafik sinyal asli
plt.subplot(3, 1, 1)
plt.plot(audio)
plt.title("Sinyal Audio Asli")
plt.xlabel("Indeks Sampel")
plt.ylabel("Amplitudo")
plt.grid(True)

# Grafik koefisien DCT
plt.subplot(3, 1, 2)
plt.plot(np.abs(koefisien))
plt.title("Koefisien DCT 1D")
plt.xlabel("Indeks Koefisien")
plt.ylabel("Magnitudo")
plt.grid(True)

# Grafik kompaksi energi
plt.subplot(3, 1, 3)
plt.plot(energi_kumulatif * 100)
plt.title("Kompaksi Energi DCT")
plt.xlabel("Indeks Koefisien")
plt.ylabel("Energi Kumulatif (%)")
plt.grid(True)

plt.tight_layout()

# Menyimpan grafik
plt.savefig(
    folder_hasil / "dct_1d_audio.png"
)

plt.show()

print("Grafik DCT 1D berhasil disimpan!")
