# Mix problem scan on a song and its Demucs stems (tools/split_stems.py), for one section.
# usage: python3 -I tools/mix_scan.py <mix.wav> <stems_dir> <start_s> <end_s>
# Prints: 1. low-end stereo per stem (L/R correlation, side vs mid), 2. octave balance of the mix and each stem
# (dB vs the mix's 1-2 kHz octave; the "residual" row = mix - sum of stems), 3. stem levels, 4. mono loss below 120 Hz.
import sys, subprocess, numpy as np
from scipy.signal import butter, sosfiltfilt, welch

mix_f, sdir, a, b = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
sr = 48000
def read(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)[int(a * sr):int(b * sr)]
db = lambda v: 20 * np.log10(np.sqrt(np.mean(v ** 2)) + 1e-12)
x = read(mix_f)
stems = {n: read(f"{sdir}/{n}.wav") for n in ("drums", "bass", "other", "vocals")}
print(f"# mix scan {mix_f}, {a:.2f}-{b:.2f} s, stems {sdir}")

print("## 1. low-end stereo: L/R correlation (1 = mono), side level vs mid level")
bands = ((None, 60), (60, 120), (120, 250))
for n, v in [("mix", x)] + list(stems.items()):
    out = []
    for lo, hi in bands:
        sos = butter(4, hi, "lowpass", fs=sr, output="sos") if lo is None else butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
        f = sosfiltfilt(sos, v, axis=0)
        c = np.corrcoef(f[:, 0], f[:, 1])[0, 1]
        out.append(f"{lo or 0:>3}-{hi} Hz corr {c:5.2f} side {db((f[:,0]-f[:,1])/2) - db((f[:,0]+f[:,1])/2):6.1f} dB")
    print(f"{n:7s} " + " | ".join(out))

print("## 2. octave balance (dB vs the mix's 1-2 kHz octave)")
edges = [31, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
fr, pm = welch(x.mean(1), sr, nperseg=8192)
ob = lambda p, lo, hi: 10 * np.log10(p[(fr >= lo) & (fr < hi)].sum() + 1e-30)
ref = ob(pm, 1000, 2000)
print("        " + " ".join(f"{edges[i]:>5}-" for i in range(len(edges) - 1)))
total = sum(stems.values())
for n, v in [("mix", x)] + list(stems.items()) + [("residual", x - total)]:
    _, p = welch(v.mean(1), sr, nperseg=8192)
    print(f"{n:8s}" + " ".join(f"{ob(p, edges[i], edges[i+1]) - ref:6.1f}" for i in range(len(edges) - 1)))

print("## 3. stem levels (RMS dBFS)")
print("  ".join(f"{n} {db(v):.1f}" for n, v in stems.items()) + f"  mix {db(x):.1f}  residual {db(x - total):.1f}")

print("## 4. mono loss below 120 Hz: low end lost when L and R are summed (phone, mono speaker)")
lp = sosfiltfilt(butter(4, 120, "lowpass", fs=sr, output="sos"), x, axis=0)
print(f"stereo {db(lp):.1f} dB, mono sum {db(lp.mean(1)):.1f} dB, loss {db(lp) - db(lp.mean(1)):.1f} dB")
