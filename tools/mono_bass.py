# Make the low end mono: removes the stereo (side) part below a crossover. Everything above stays as it is.
# usage: python3 -I tools/mono_bass.py <in.wav> <out_f32.wav> [crossover_hz=120]
# Why: out-of-phase low end (L and R pushing opposite ways) smears the bass and cancels on a phone or a
# mono speaker. Mid/side: side_low = zero-phase lowpass of side, new side = side - side_low, so above the
# crossover the output equals the input, and with no side the output equals the input.
import sys, subprocess, numpy as np
from scipy.signal import butter, sosfiltfilt

src, dst = sys.argv[1], sys.argv[2]
fc = float(sys.argv[3]) if len(sys.argv) > 3 else 120.0
sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip())
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-f", "f32le", "-ac", "2", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
m, s = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
s_low = sosfiltfilt(butter(4, fc, "lowpass", fs=sr, output="sos"), s)
s2 = s - s_low
y = np.stack([m + s2, m - s2], axis=1)
lp = butter(4, fc, "lowpass", fs=sr, output="sos")
for n, v in (("in ", x), ("out", y)):
    b = sosfiltfilt(lp, v, axis=0)
    print(f"{n}: below {fc:.0f} Hz L/R corr {np.corrcoef(b[:, 0], b[:, 1])[0, 1]:.3f}; side removed RMS "
          f"{20*np.log10(np.sqrt(np.mean(s_low**2)) + 1e-12):.1f} dBFS")
print(f"max change above crossover check: high-passed difference RMS "
      f"{20*np.log10(np.sqrt(np.mean(sosfiltfilt(butter(4, fc * 4, 'highpass', fs=sr, output='sos'), y - x, axis=0)**2)) + 1e-12):.1f} dBFS")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f64le", "-ar", str(sr), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", dst],
               input=y.tobytes(), check=True)
