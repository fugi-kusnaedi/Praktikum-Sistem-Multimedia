import cv2
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

# Menentukan lokasi folder
folder = Path(__file__).resolve().parent
folder_hasil = folder / "hasil"
folder_hasil.mkdir(exist_ok=True)

# Membaca dua gambar grayscale
gambar1 = cv2.imread(
    str(folder / "input_gambar_1.png"),
    cv2.IMREAD_GRAYSCALE
)

gambar2 = cv2.imread(
    str(folder / "input_gambar_2.png"),
    cv2.IMREAD_GRAYSCALE
)

# Memeriksa gambar
if gambar1 is None or gambar2 is None:
    raise FileNotFoundError("Salah satu gambar tidak ditemukan!")

print("Kedua gambar berhasil dibaca")
print("Dimensi gambar 1:", gambar1.shape)
print("Dimensi gambar 2:", gambar2.shape)

# Menghitung histogram gambar pertama
histogram1 = cv2.calcHist(
    [gambar1],
    [0],
    None,
    [256],
    [0, 256]
)

# Menghitung histogram gambar kedua
histogram2 = cv2.calcHist(
    [gambar2],
    [0],
    None,
    [256],
    [0, 256]
)

print("Histogram kedua gambar berhasil dihitung")

# Membuat area visualisasi
plt.figure(figsize=(12, 8))

# Menampilkan gambar pertama
plt.subplot(2, 2, 1)
plt.imshow(gambar1, cmap="gray")
plt.title("Gambar 1 - Kontras Rendah")
plt.axis("off")

# Menampilkan histogram pertama
plt.subplot(2, 2, 2)
plt.plot(histogram1, color="blue")
plt.title("Histogram Gambar 1")
plt.xlabel("Intensitas Piksel")
plt.ylabel("Frekuensi")
plt.xlim([0, 256])
plt.grid(True)

# Menampilkan gambar kedua
plt.subplot(2, 2, 3)
plt.imshow(gambar2, cmap="gray")
plt.title("Gambar 2 - Kontras Tinggi")
plt.axis("off")

# Menampilkan histogram kedua
plt.subplot(2, 2, 4)
plt.plot(histogram2, color="red")
plt.title("Histogram Gambar 2")
plt.xlabel("Intensitas Piksel")
plt.ylabel("Frekuensi")
plt.xlim([0, 256])
plt.grid(True)

plt.tight_layout()

# Menyimpan hasil
plt.savefig(
    folder_hasil / "perbandingan_histogram.png"
)

plt.show()

print("Perbandingan histogram selesai!")
