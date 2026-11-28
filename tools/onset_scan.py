# Find voice "hits" in a time range: loudest 10 ms moments above 300 Hz, with their loud region,
# click spike, and 700-1500 Hz "honk" excess. Check each hit by ear or spectrogram: piano/drum hits
# also show up here.
# usage: python3 -I tools/onset_scan.py <file> <start_s> <end_s> [top_n]
import sys, subprocess, numpy as np
from scipy import signal

path, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
top = int(sys.argv[4]) if len(sys.argv) > 4 else 15
sr = 44100
raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t0), "-t", str(t1 - t0), "-i", path, "-ac", "1", "-ar", str(sr),
                      "-f", "f32le", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).astype(np.float64)
hp = signal.sosfilt(signal.butter(4, 300, btype="high", fs=sr, output="sos"), x)
f1 = signal.sosfilt(signal.butter(3, [700, 1500], btype="band", fs=sr, output="sos"), x)
h = int(0.01 * sr); n = len(hp) // h
env = lambda y: 20 * np.log10(np.sqrt((y[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-9)
e, ef = env(hp), env(f1)
h5 = int(0.002 * sr); n5 = len(hp) // h5
e5 = 20 * np.log10(np.sqrt((hp[:n5 * h5].reshape(n5, h5) ** 2).mean(1)) + 1e-9)
med = np.median(e[e > np.percentile(e, 50)])
print(f"Median level of the louder half (>300 Hz): {med:.1f} dB")
print("time      max10ms  vs-median  region            click   honk")
seen = []
for i in np.argsort(e)[::-1]:
    t = t0 + i * 0.01
    if any(abs(t - s) < 0.15 for s in seen): continue
    seen.append(t)
    l = i
    while l > 0 and e[l - 1] > e[i] - 6: l -= 1
    r = i
    while r < n - 1 and e[r + 1] > e[i] - 6: r += 1
    j = int((i * 0.01) / 0.002)
    click = e5[j - 2:j + 3].max() - np.mean(e5[j + 8:j + 40]) if j + 40 < n5 else 0
    honk = 10 * np.log10(np.mean(10 ** (ef[l:r + 1] / 10))) - 10 * np.log10(np.mean(10 ** (ef[r + 1:r + 60] / 10)) + 1e-20)
    print(f"{t:8.2f}  {e[i]:7.1f}  {e[i]-med:+6.1f}    {t0+l*0.01:.2f}-{t0+(r+1)*0.01:.2f}   {click:+5.1f}  {honk:+5.1f}")
    if len(seen) >= top: break
print("Guide: compare with the spot the listener flagged; fix spots as loud or louder, not everything.")
