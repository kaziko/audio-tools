# High-end check: band levels, hard cut-off, tones, hiss, noise-likeness, band copying,
# stereo width per band, flicker rates, transient smear.
# usage: python3 -I tools/hf_check.py <file>
import sys, subprocess, numpy as np
from scipy import signal

path = sys.argv[1]
sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout.strip())
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-f", "f32le", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
mono = x.mean(1); side = (x[:, 0] - x[:, 1]) / 2
nyq = sr / 2

# 1. Average spectrum per band, trend from 8-15 kHz, cut-off
f, P = signal.welch(mono, sr, nperseg=16384)
_, Ps = signal.welch(side, sr, nperseg=16384)
db, dbs = 10 * np.log10(P + 1e-20), 10 * np.log10(Ps + 1e-20)
m = (f >= 8000) & (f < 15000)
c = np.polyfit(np.log2(f[m]), db[m], 1)
print("1. Band level (dB), trend from 8-15 kHz, excess over trend:")
for lo in range(12000, int(nyq), 1000):
    mm = (f >= lo) & (f < lo + 1000)
    tr = np.polyval(c, np.log2(f[mm])).mean()
    print(f"   {lo/1000:4.0f}-{lo/1000+1:4.0f} kHz: mid {db[mm].mean():7.1f}  side {dbs[mm].mean():7.1f}  excess {db[mm].mean()-tr:+6.1f}")
edges = np.arange(12000, nyq - 500, 250)
lv = np.array([db[(f >= e) & (f < e + 250)].mean() for e in edges])
fall = lv[2:] - lv[:-2]                             # change over 500 Hz
i = np.argmin(fall)
print(f"   hard cut-off at ~{edges[i+1]/1000:.2f} kHz ({fall[i]:.0f} dB within 500 Hz)" if fall[i] < -15
      else "   no hard cut-off found")

# 2. Narrow tones 14 kHz-Nyquist
med = signal.medfilt(db, 31)
idx = np.where((f >= 14000) & (db - med > 6))[0]
print("\n2. Narrow tones >6 dB above local floor:", [(round(f[i]), round(float(db[i] - med[i]), 1)) for i in idx][:20] or "none")

# 3. Constant hiss: HF level in the quietest frames vs music
nfft, hop = 2048, 512
fs, ts, Z = signal.stft(mono, sr, nperseg=nfft, noverlap=nfft - hop)
A = np.abs(Z) ** 2
bt = lambda lo, hi: 10 * np.log10(A[(fs >= lo) & (fs < hi)].mean(0) + 1e-20)
mus, hf = bt(8000, 16000), bt(16000, min(20000, nyq))
q = mus < np.percentile(mus, 5)
print(f"\n3. Quietest 5% of frames: 8-16k {np.median(mus[q]):.1f} dB, 16-20k {np.median(hf[q]):.1f} dB "
      f"(a hiss layer stays high when the music is quiet)")

# 4. Spectral flatness
act = A[(fs > 200) & (fs < 8000)].sum(0); act = act > np.percentile(act, 30)
print("\n4. Spectral flatness (0 = tonal, 1 = noise), active frames:")
for lo, hi in [(2000, 4000), (4000, 8000), (8000, 12000), (12000, 16000), (16000, 20000)]:
    if hi > nyq: break
    B = A[(fs >= lo) & (fs < hi)][:, act] + 1e-20
    print(f"   {lo/1000:4.0f}-{hi/1000:4.0f} kHz: {np.median(np.exp(np.log(B).mean(0)) / B.mean(0)):.2f}")

# 5. Band copying (SBR-like patching): fine structure of 16-20k vs shifted lower bands
Ld = np.log(A[:, act] + 1e-20); Ld = Ld - signal.medfilt2d(Ld, (31, 1))
df = fs[1] - fs[0]
def match(lo, hi, shifts):
    ti = np.where((fs >= lo) & (fs < hi))[0]
    return np.array([np.mean([np.corrcoef(Ld[ti - int(round(s / df)), j], Ld[ti, j])[0, 1]
                              for j in range(0, Ld.shape[1], 20)]) for s in shifts])
r = match(16000, 20000, np.arange(2000, 12001, 500)); ref = match(10000, 14000, np.arange(2000, 8001, 500))
print(f"\n5. Band copying: 16-20k max match {r.max():.3f} (reference 10-14k max {ref.max():.3f}; much higher = copied)")

# 6. Stereo width per band
print("\n6. Left/right correlation (1 = mono):")
for lo, hi in [(200, 2000), (2000, 8000), (8000, 12000), (12000, 16000), (16000, 20000)]:
    if hi >= nyq: break
    y = signal.sosfilt(signal.butter(4, [lo, hi], btype="band", fs=sr, output="sos"), x, axis=0)
    print(f"   {lo/1000:5.1f}-{hi/1000:4.0f} kHz: {np.corrcoef(y[:, 0], y[:, 1])[0, 1]:.2f}")

# 7. Flicker rates in band envelopes (compare with tempo multiples: BPM/60 * n)
print("\n7. Strongest flicker rates in band envelopes:")
fr = sr / hop
for lo, hi in [(4000, 8000), (16000, 20000)]:
    e = np.log(A[(fs >= lo) & (fs < hi)].sum(0) + 1e-20); e = e - signal.medfilt(e, 51)
    mf, mp = signal.welch(e, fr, nperseg=1024); mm = mf > 15
    rel = 10 * np.log10(mp[mm] / np.median(mp[mm])); i = np.argsort(rel)[::-1][:3]
    print(f"   {lo/1000:4.0f}-{hi/1000:4.0f} kHz: " + ", ".join(f"{mf[mm][k]:.1f} Hz (+{rel[k]:.1f} dB)" for k in i))

# 8. Transient smear: HF rise time vs 6-10 kHz on sharp onsets
h = int(0.002 * sr)
def env(lo, hi):
    y = signal.sosfiltfilt(signal.butter(4, [lo, hi], btype="band", fs=sr, output="sos"), mono); n = len(y) // h
    return np.log(np.sqrt((y[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-9)
em, eh = env(6000, 10000), env(16000, min(20000, nyq - 500))
d = em[3:] - em[:-3]; pk, _ = signal.find_peaks(d, height=np.percentile(d, 99.5), distance=50)
lags, rat = [], []
for p in pk:
    if p < 20 or p > len(eh) - 30: continue
    a, b = em[p - 15:p + 20], eh[p - 15:p + 20]
    if b.max() - b[:8].mean() < 3: continue
    lags.append((np.argmax(np.diff(b)) - np.argmax(np.diff(a))) * 2)
    rat.append((b.max() - b[:8].mean()) / (a.max() - a[:8].mean()))
if lags:
    lags = np.array(lags)
    print(f"\n8. Transients: {len(lags)} onsets; HF rise vs 6-10k median {np.median(lags):+.0f} ms, "
          f"late >6 ms in {100*np.mean(lags>6):.0f}%, HF attack strength {np.median(rat):.2f}x")
else:
    print("\n8. Transients: no sharp onsets found")
