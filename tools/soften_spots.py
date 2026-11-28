# Soften short spots: lower a frequency band during given times, with smooth cosine fades.
# Output: float32 WAV at the input sample rate (convert to 24-bit with ffmpeg -c:a pcm_s24le).
# usage: python3 -I tools/soften_spots.py <in> <out_f32.wav> <mode> spot [spot ...]
#   mode: high:<hz>        affect only above <hz>   (word-start clicks; e.g. high:200)
#         band:<lo>:<hi>   affect only <lo>-<hi> Hz (vowel "honk"; e.g. band:650:1300)
#         low:<hz>         affect only below <hz>   (booms; e.g. low:120)
#   spot: start:end:cut_db[:fade_in_s[:fade_out_s]]   defaults fade_in 0.003, fade_out 0.03
#   example: soften_spots.py in.wav out.wav high:200 216.657:216.678:-9 211.328:211.345:-6
import sys, subprocess, numpy as np
from scipy import signal
from scipy.io import wavfile

src, dst, mode = sys.argv[1], sys.argv[2], sys.argv[3].split(":")
sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip())
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-f", "f32le", "-ac", "2", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
if mode[0] == "high":
    sos = signal.butter(4, float(mode[1]), btype="high", fs=sr, output="sos")
elif mode[0] == "low":
    sos = signal.butter(4, float(mode[1]), fs=sr, output="sos")
else:
    sos = signal.butter(3, [float(mode[1]), float(mode[2])], btype="band", fs=sr, output="sos")
part = signal.sosfiltfilt(sos, x, axis=0)          # zero-phase: no smearing
red = np.zeros(len(x))
for spec in sys.argv[4:]:
    v = [float(p) for p in spec.split(":")]
    a, b, db = v[:3]; fi = v[3] if len(v) > 3 else 0.003; fo = v[4] if len(v) > 4 else 0.03
    k = 1 - 10 ** (db / 20)
    i0, i1, ni, no = int(a * sr), int(b * sr), max(int(fi * sr), 1), max(int(fo * sr), 1)
    red[i0:i1] = np.maximum(red[i0:i1], k)
    red[i0 - ni:i0] = np.maximum(red[i0 - ni:i0], k * 0.5 * (1 - np.cos(np.linspace(0, np.pi, ni))))
    red[i1:i1 + no] = np.maximum(red[i1:i1 + no], k * 0.5 * (1 + np.cos(np.linspace(0, np.pi, no))))
y = x - red[:, None] * part
print(f"peak {20*np.log10(np.abs(y).max()):.2f} dBFS, sample rate {sr}")
wavfile.write(dst, sr, y.astype(np.float32))
