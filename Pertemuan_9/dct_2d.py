import cv2
import numpy as np
import matplotlib.pyplot as plt
from scipy.fftpack import dct
from pathlib import Path

# Menentukan lokasi folder
folder = Path(__file__).resolve().parent
folder_hasil = folder / "hasil"
folder_hasil.mkdir(exist_ok=True)

# Membaca gambar grayscale
gambar = cv2.imread(
    str(folder / "input_gambar.png"),
    cv2.IMREAD_GRAYSCALE
)

if gambar is None:
    raise FileNotFoundError(
        "Gambar tidak ditemukan!"
    )

print("Gambar berhasil dibaca")
print("Dimensi gambar:", gambar.shape)

# Mengambil blok gambar 8x8
blok = gambar[:8, :8].astype(float)

# Mengurangi nilai piksel sebesar 128
blok = blok - 128

print("\nBLOK GAMBAR 8x8")
print(blok)

# Fungsi DCT 2D
def dct2(data):

    return dct(
        dct(data.T, norm="ortho").T,
        norm="ortho"
    )

# Melakukan DCT 2D
koefisien = dct2(blok)

print("\nMATRIKS KOEFISIEN DCT 2D")
print(np.round(koefisien, 2))

# Membuat visualisasi
plt.figure(figsize=(10, 5))

# Menampilkan blok gambar asli
plt.subplot(1, 2, 1)

plt.imshow(
    blok + 128,
    cmap="gray",
    vmin=0,
    vmax=255
)

plt.title("Blok Gambar Asli")
plt.axis("off")

# Menampilkan heatmap koefisien DCT
plt.subplot(1, 2, 2)

plt.imshow(
    np.log1p(np.abs(koefisien)),
    cmap="viridis"
)

plt.colorbar(label="Log Magnitudo")

plt.title("Heatmap Koefisien DCT 2D")
plt.xlabel("Frekuensi Horizontal")
plt.ylabel("Frekuensi Vertikal")

plt.tight_layout()

# Menyimpan hasil
plt.savefig(
    folder_hasil / "dct_2d_gambar.png"
)

plt.show()

print("Hasil DCT 2D berhasil disimpan!")
