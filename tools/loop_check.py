# Check the wrap of a looping game file and write a listening preview of the wrap.
# usage: python3 -I tools/loop_check.py <loop file (ogg/wav)> <preview.wav> [seconds_each_side=8]
# Reads the file as the game plays it (decoded), joins its end to its start, and prints:
#  - the sample jump at the wrap against the jumps inside the file (a click shows as a jump far above p99.9)
#  - the 50 ms level just before and just after the wrap
# The preview is: last N s + first N s, so you hear the wrap in the middle (at N s).
import sys, subprocess, numpy as np

f, prev = sys.argv[1], sys.argv[2]
n_side = float(sys.argv[3]) if len(sys.argv) > 3 else 8.0
sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", f], capture_output=True, text=True, check=True).stdout.strip())
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "2", "-f", "f32le", "-"], capture_output=True, check=True).stdout
y = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
d = np.abs(np.diff(y, axis=0)).max(1)
wrap = np.abs(y[0] - y[-1]).max()
p999 = np.percentile(d, 99.9)
w = int(0.05 * sr)
db = lambda a: 10 * np.log10((a ** 2).mean() + 1e-12)
print(f"file {f}: {len(y)} samples, {len(y)/sr:.3f} s at {sr} Hz")
print(f"jump at the wrap {wrap:.5f}; inside: median {np.median(d):.5f}, p99.9 {p999:.5f}, max {d.max():.5f}"
      f"  -> {'CLICK RISK' if wrap > p999 else 'OK'}")
print(f"level 50 ms before the wrap {db(y[-w:]):.1f} dB, after {db(y[:w]):.1f} dB")
n = int(n_side * sr)
z = np.concatenate([y[-n:], y[:n]]).astype(np.float32)
z.tofile(prev + ".raw")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", prev + ".raw",
                "-c:a", "pcm_s24le", prev], check=True)
subprocess.run(["rm", prev + ".raw"], check=True)
print(f"preview {prev}: the wrap is at {n_side:.1f} s")
