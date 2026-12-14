import numpy as np
import matplotlib.pyplot as plt
from scipy.io import wavfile
from pathlib import Path

# Menentukan lokasi folder
folder = Path(__file__).resolve().parent
folder_hasil = folder / "hasil"
folder_hasil.mkdir(exist_ok=True)

# Membaca dua file audio
sample_rate1, audio1 = wavfile.read(
    folder / "input_audio_1.wav"
)

sample_rate2, audio2 = wavfile.read(
    folder / "input_audio_2.wav"
)

# Memeriksa sample rate
if sample_rate1 != sample_rate2:
    raise ValueError(
        "Kedua audio harus memiliki sample rate yang sama!"
    )

# Mengubah stereo menjadi mono
if audio1.ndim > 1:
    audio1 = audio1.astype(float).mean(axis=1)

if audio2.ndim > 1:
    audio2 = audio2.astype(float).mean(axis=1)

audio1 = audio1.astype(float)
audio2 = audio2.astype(float)

print("Kedua audio berhasil dibaca")
print("Sample Rate:", sample_rate1, "Hz")
print("Jumlah Sampel Audio 1:", len(audio1))
print("Jumlah Sampel Audio 2:", len(audio2))

# Menghitung FFT audio pertama
fft1 = np.fft.fft(audio1)

# Menghitung FFT audio kedua
fft2 = np.fft.fft(audio2)

# Menghitung frekuensi masing-masing audio
frekuensi1 = np.fft.fftfreq(
    len(audio1),
    d=1/sample_rate1
)

frekuensi2 = np.fft.fftfreq(
    len(audio2),
    d=1/sample_rate2
)

# Menghitung magnitudo
magnitudo1 = np.abs(fft1) / len(audio1)
magnitudo2 = np.abs(fft2) / len(audio2)

print("FFT kedua audio berhasil dihitung")

# Mengambil frekuensi positif audio pertama
indeks1 = frekuensi1 >= 0

freq1 = frekuensi1[indeks1]
mag1 = magnitudo1[indeks1]

# Mengambil frekuensi positif audio kedua
indeks2 = frekuensi2 >= 0

freq2 = frekuensi2[indeks2]
mag2 = magnitudo2[indeks2]

# Membuat visualisasi
plt.figure(figsize=(12, 8))

# Spektrum audio pertama
plt.subplot(2, 1, 1)

plt.plot(freq1, mag1)

plt.title("Spektrum Audio 1")
plt.xlabel("Frekuensi (Hz)")
plt.ylabel("Magnitudo")
plt.xlim(0, sample_rate1 / 2)
plt.grid(True)

# Spektrum audio kedua
plt.subplot(2, 1, 2)

plt.plot(freq2, mag2)

plt.title("Spektrum Audio 2")
plt.xlabel("Frekuensi (Hz)")
plt.ylabel("Magnitudo")
plt.xlim(0, sample_rate2 / 2)
plt.grid(True)

plt.tight_layout()

# Menyimpan hasil
plt.savefig(
    folder_hasil / "perbandingan_spektrum.png"
)

plt.show()

print("Perbandingan spektrum audio selesai!")
