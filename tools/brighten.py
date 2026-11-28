# Brighten a dark mix: a zero-phase high shelf, and optionally an exciter (new upper harmonics), per stem.
# usage: python3 -I tools/brighten.py <mix.wav> <out_f32.wav> <shelf_hz> <shelf_db> <excite_db> [stem.wav ...]
#   option dip=<lo_hz>:<hi_hz>:<db> (anywhere after excite_db): a zero-phase cut of a band, out = in - (1 - g) * BP(in),
#          BP = 2nd-order Butterworth band-pass run forward and back; for low-mid mud, e.g. dip=200:500:-3.
#   shelf: out = in + (g - 1) * HP(in), HP = 2nd-order Butterworth high-pass run forward and back (zero phase),
#          so the response is 1 + (g - 1)|H|^2: flat below shelf_hz, +shelf_db well above it, no phase shift.
#   exciter: the 2-6 kHz band of the stem, through tanh at a fixed drive (4 / its 99.9th-percentile level),
#          high-passed at 6 kHz (zero phase, 8th order). Only the new content above 6 kHz is added, at excite_db
#          relative to the 2-6 kHz band's RMS. excite_db "off" = no exciter.
#   With stems: each listed stem is processed and out = mix + sum(processed stem - stem), so the rest of the
#   mix is untouched. With no stems the whole mix is processed.
# Prints the octave change (out vs in) so the effect can be checked against what was asked for.
import sys, subprocess, numpy as np
from scipy.signal import butter, sosfiltfilt, welch

src, dst, fc, sh_db, ex = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
opts = dict(a.split("=", 1) for a in sys.argv[6:] if "=" in a)
stem_files = [a for a in sys.argv[6:] if "=" not in a]
sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip())
def read(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-ac", "2", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
x = read(src)
db = lambda v: 20 * np.log10(np.sqrt(np.mean(v ** 2)) + 1e-12)

def process(s):
    g = 10 ** (sh_db / 20)
    y = s + (g - 1) * sosfiltfilt(butter(2, fc, "highpass", fs=sr, output="sos"), s, axis=0)
    if "dip" in opts:
        lo, hi, d = (float(v) for v in opts["dip"].split(":"))
        y = y - (1 - 10 ** (d / 20)) * sosfiltfilt(butter(2, [lo, hi], "bandpass", fs=sr, output="sos"), s, axis=0)
    if ex != "off":
        band = sosfiltfilt(butter(4, [2000, 6000], "bandpass", fs=sr, output="sos"), s, axis=0)
        drive = 4.0 / (np.percentile(np.abs(band), 99.9) + 1e-12)
        h = sosfiltfilt(butter(8, 6000, "highpass", fs=sr, output="sos"), np.tanh(drive * band), axis=0)
        h *= 10 ** ((db(band) + float(ex)) / 20) / (np.sqrt(np.mean(h ** 2)) + 1e-12)
        print(f"  exciter: 2-6 kHz band RMS {db(band):.1f} dBFS, added >6 kHz RMS {db(h):.1f} dBFS")
        y = y + h
    return y

if stem_files:
    y = x.copy()
    for f in stem_files:
        s = read(f); assert len(s) == len(x), f"{f}: {len(s)} samples, mix has {len(x)}"
        print(f"stem {f}"); y += process(s) - s
else:
    print("whole mix"); y = process(x)

edges = [63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
fr, pi = welch(x.mean(1), sr, nperseg=8192); _, po = welch(y.mean(1), sr, nperseg=8192)
ob = lambda p, lo, hi: 10 * np.log10(p[(fr >= lo) & (fr < hi)].sum() + 1e-30)
print("octave change out vs in (dB): " + "  ".join(f"{edges[i]}-{edges[i+1]}: {ob(po, edges[i], edges[i+1]) - ob(pi, edges[i], edges[i+1]):+.1f}"
                                         for i in range(len(edges) - 1)))
print(f"peak in {20*np.log10(np.abs(x).max()):.2f} dBFS, out {20*np.log10(np.abs(y).max()):.2f} dBFS")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f64le", "-ar", str(sr), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", dst],
               input=y.tobytes(), check=True)
