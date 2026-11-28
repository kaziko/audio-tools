# Transient shaper ("punch") for a full mix: makes drum attacks louder for a few ms. Nothing else changes.
# usage: python3 -I tools/punch.py <in.wav> <out_f32.wav> [low_db=4] [mid_db=2] [max_db=6] [drums_stem.wav]
#   With a drums stem (tools/split_stems.py): detect and shape the stem's bands only, and write
#   out = mix + (shaped drums - drums). Bass, synths and vocals stay exactly as they are.
#   low band  (< 150 Hz): kick.         low_db = attack boost strength for this band
#   mid band  (150 Hz - 2.5 kHz): snare body, toms.  mid_db = strength for this band
#   high band (> 2.5 kHz): left unchanged (vocal consonants and hats get harsh fast)
# How: per band, a fast and a slow power envelope (low 8/80 ms, mid 2/40 ms). Where fast > slow, an attack is starting:
# gain = strength * (fast/slow in dB) / 6, between 0 and max_db, smoothed over 5 ms. Sustain is never cut.
# A gate: no boost where the band's fast power is below -40 dBFS.
# Bands are split with zero-phase filters and the high band is in - low - mid, so with 0 dB the output = input.
import sys, numpy as np, subprocess
from scipy.signal import butter, sosfiltfilt, lfilter

src, dst = sys.argv[1], sys.argv[2]
low_db = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
mid_db = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
max_db = float(sys.argv[5]) if len(sys.argv) > 5 else 6.0
stem = sys.argv[6] if len(sys.argv) > 6 else None
gate_db = -40.0   # band power below this (dBFS) is never boosted

sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip())
def read(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-ac", "2", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
x = read(src)
d = read(stem) if stem else x       # the signal that is detected and shaped
assert len(d) == len(x), f"stem has {len(d)} samples, mix has {len(x)}"

def band(x, lo, hi):
    if lo is None: sos = butter(4, hi, "lowpass", fs=sr, output="sos")
    else: sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
    return sosfiltfilt(sos, x, axis=0)

def onepole(v, ms):
    a = np.exp(-1.0 / (sr * ms / 1000.0))
    return lfilter([1 - a], [1, -a], v)

def shaper(b, strength, fast_ms, slow_ms):
    # Detector on power (squared), linked stereo: same gain on L and R, no image shift.
    # fast_ms must be longer than one wave period of the band (50 Hz = 20 ms period, so ~8 ms on power),
    # or the fast envelope follows each wave cycle and every bass note looks like an attack.
    det = (b ** 2).max(axis=1) + 1e-12
    fast, slow = onepole(det, fast_ms), onepole(det, slow_ms)
    g_db = np.clip(strength * 10 * np.log10(fast / slow) / 6.0, 0, max_db)
    g_db[10 * np.log10(fast) < gate_db] = 0     # gate: no boost on near-silence (only noise or bleed there)
    g_db = onepole(g_db, 5.0)
    return g_db

low = band(d, None, 150)
mid = band(d, 150, 2500)
high = d - low - mid
g_low, g_mid = shaper(low, low_db, 8.0, 80.0), shaper(mid, mid_db, 2.0, 40.0)
shaped = low * 10 ** (g_low[:, None] / 20) + mid * 10 ** (g_mid[:, None] / 20) + high
y = x + (shaped - d)                # without a stem, d is x and this is just the shaped mix
print(f"mode: {'drums stem ' + stem if stem else 'whole mix'}; added change RMS "
      f"{20*np.log10(np.sqrt(np.mean((shaped - d)**2)) + 1e-12):.1f} dBFS")

for n, g in (("low", g_low), ("mid", g_mid)):
    on = np.flatnonzero((g[1:] > 1) & (g[:-1] <= 1))
    if len(on): on = on[np.r_[True, np.diff(on) > 0.06 * sr]]   # one hit = boosts less than 60 ms apart
    print(f"{n}: gain > 1 dB in {np.mean(g > 1) * 100:.1f}% of samples, {len(on) / (len(g) / sr):.2f} boosts/s, p99 {np.percentile(g, 99):.2f} dB, max {g.max():.2f} dB")
print(f"rebuild error with no gain (low+mid+high vs input): {np.abs(low + mid + high - d).max():.2e}")
print(f"peak in {20*np.log10(np.abs(x).max()):.2f} dBFS, out {20*np.log10(np.abs(y).max()):.2f} dBFS")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f64le", "-ar", str(sr), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", dst],
               input=y.astype(np.float64).tobytes(), check=True)
