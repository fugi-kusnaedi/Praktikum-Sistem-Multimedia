import cv2
import numpy as np
import matplotlib.pyplot as plt
from scipy.fftpack import dct, idct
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

gambar = gambar.astype(float)

# Fungsi DCT 2D
def dct2(data):

    return dct(
        dct(data.T, norm="ortho").T,
        norm="ortho"
    )

# Fungsi IDCT 2D
def idct2(data):

    return idct(
        idct(data.T, norm="ortho").T,
        norm="ortho"
    )

# Melakukan DCT
koefisien = dct2(gambar)

print("DCT berhasil diterapkan")

# Menentukan nilai threshold
daftar_threshold = [10, 30, 60]

# Membuat visualisasi
plt.figure(figsize=(12, 8))

# Menampilkan gambar asli
plt.subplot(2, 2, 1)

plt.imshow(
    gambar,
    cmap="gray",
    vmin=0,
    vmax=255
)

plt.title("Gambar Asli")
plt.axis("off")

for i, ambang in enumerate(daftar_threshold):

    # Menyalin koefisien DCT
    koefisien_baru = koefisien.copy()

    # Melakukan thresholding
    koefisien_baru[
        np.abs(koefisien_baru) < ambang
    ] = 0

    # Melakukan rekonstruksi IDCT
    hasil = idct2(koefisien_baru)

    # Membatasi nilai piksel
    hasil = np.clip(hasil, 0, 255)

    # Menghitung jumlah koefisien nol
    jumlah_nol = np.sum(
        koefisien_baru == 0
    )

    total = koefisien_baru.size

    print("\nThreshold:", ambang)

    print(
        "Jumlah koefisien nol:",
        jumlah_nol
    )

    print(
        "Persentase koefisien nol:",
        round(jumlah_nol / total * 100, 2),
        "%"
    )

    # Menampilkan hasil rekonstruksi
    plt.subplot(2, 2, i + 2)

    plt.imshow(
        hasil,
        cmap="gray",
        vmin=0,
        vmax=255
    )

    plt.title(f"Threshold {ambang}")
    plt.axis("off")

    # Menyimpan gambar
    nama_file = (
        f"rekonstruksi_threshold_{ambang}.png"
    )

    cv2.imwrite(
        str(folder_hasil / nama_file),
        hasil.astype(np.uint8)
    )

plt.tight_layout()

plt.savefig(
    folder_hasil / "perbandingan_threshold.png"
)

plt.show()

print("Proses thresholding dan IDCT selesai!")
