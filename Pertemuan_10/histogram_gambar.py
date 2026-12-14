import cv2
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

# Menentukan lokasi folder
folder = Path(__file__).resolve().parent
folder_hasil = folder / "hasil"
folder_hasil.mkdir(exist_ok=True)

# Membaca gambar grayscale
gambar = cv2.imread(
    str(folder / "input_gambar_1.png"),
    cv2.IMREAD_GRAYSCALE
)

# Memeriksa apakah gambar berhasil dibaca
if gambar is None:
    raise FileNotFoundError("Gambar tidak ditemukan!")

print("Gambar berhasil dibaca")
print("Dimensi gambar:", gambar.shape)
print("Nilai intensitas minimum:", gambar.min())
print("Nilai intensitas maksimum:", gambar.max())

# Menghitung histogram gambar
histogram = cv2.calcHist(
    [gambar],
    [0],
    None,
    [256],
    [0, 256]
)

print("\nHISTOGRAM GAMBAR")
print("Jumlah nilai histogram:", len(histogram))
print("Total piksel:", int(np.sum(histogram)))

# Membuat visualisasi
plt.figure(figsize=(12, 5))

# Menampilkan gambar asli
plt.subplot(1, 2, 1)
plt.imshow(gambar, cmap="gray")
plt.title("Gambar Grayscale")
plt.axis("off")

# Menampilkan histogram
plt.subplot(1, 2, 2)
plt.plot(histogram, color="black")
plt.title("Histogram Gambar")
plt.xlabel("Intensitas Piksel")
plt.ylabel("Frekuensi")
plt.xlim([0, 256])
plt.grid(True)

plt.tight_layout()

# Menyimpan hasil
plt.savefig(
    folder_hasil / "histogram_gambar.png"
)

plt.show()

print("Histogram berhasil dibuat!")
