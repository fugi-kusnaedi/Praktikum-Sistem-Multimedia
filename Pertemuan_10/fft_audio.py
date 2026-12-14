import numpy as np
import matplotlib.pyplot as plt
from scipy.io import wavfile
from pathlib import Path

# Menentukan lokasi folder
folder = Path(__file__).resolve().parent
folder_hasil = folder / "hasil"
folder_hasil.mkdir(exist_ok=True)

# Membaca file audio
sample_rate, audio = wavfile.read(
    folder / "input_audio_1.wav"
)

# Mengubah stereo menjadi mono
if audio.ndim > 1:
    audio = audio.astype(float).mean(axis=1)

audio = audio.astype(float)

print("Audio berhasil dibaca")
print("Sample Rate:", sample_rate, "Hz")
print("Jumlah Sampel:", len(audio))
print("Durasi Audio:", len(audio) / sample_rate,
      "detik")

# Menghitung FFT
hasil_fft = np.fft.fft(audio)
# Menghitung frekuensi
frekuensi = np.fft.fftfreq(
    len(audio),
    d=1/sample_rate
)

# Menghitung magnitude spectrum
magnitudo = np.abs(hasil_fft)

print("\nHASIL FFT")
print("Jumlah Koefisien FFT:", len(hasil_fft))
print("Jumlah Data Frekuensi:", len(frekuensi))

# Mengambil bagian frekuensi positif
jumlah = len(audio)

indeks = frekuensi >= 0

frekuensi_positif = frekuensi[indeks]

magnitudo_positif = (
    magnitudo[indeks] / jumlah
)

# Membuat visualisasi
plt.figure(figsize=(12, 5))

plt.plot(
    frekuensi_positif,
    magnitudo_positif
)

plt.title("Spektrum Frekuensi Audio")
plt.xlabel("Frekuensi (Hz)")
plt.ylabel("Magnitudo")
plt.grid(True)

# Membatasi tampilan sampai frekuensi Nyquist
plt.xlim(0, sample_rate / 2)

plt.tight_layout()

# Menyimpan hasil
plt.savefig(
    folder_hasil / "spektrum_audio.png"
)

plt.show()

print("Spektrum FFT berhasil dibuat!")
