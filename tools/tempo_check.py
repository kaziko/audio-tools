# Tempo steadiness: global and local BPM, beat tracking, drift from a fixed grid.
# usage: python3 -I tools/tempo_check.py <file> [grid_start_s grid_end_s [bpm_lo bpm_hi]]
#   grid range: the part with a steady beat (skip spoken/ambient intros and outros)
#   bpm range: default 65-135; pass e.g. 120 180 for fast songs
import sys, subprocess, numpy as np
from scipy import signal

path = sys.argv[1]
sr = 48000
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).astype(np.float64)
dur = len(x) / sr
g0, g1 = (float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else (8.0, dur - 8)
B_LO, B_HI = (float(sys.argv[4]), float(sys.argv[5])) if len(sys.argv) > 5 else (65.0, 135.0)
hop = 240; fps = sr / hop
_, _, Z = signal.stft(x, sr, nperseg=2048, noverlap=2048 - hop, boundary=None)
L = np.log1p(1000 * np.abs(Z))
on = np.maximum(L[:, 1:] - L[:, :-1], 0).sum(0)
on = np.maximum(on - signal.medfilt(on, 61), 0); on /= on.std() + 1e-9

def ac_tempo(env, prior=None, lo=B_LO, hi=B_HI):
    env = env - env.mean(); ac = np.correlate(env, env, "full")[len(env) - 1:]
    bpm = 60 * fps / np.maximum(np.arange(len(ac)), 1)
    m = (bpm >= lo) & (bpm <= hi)
    if prior: m &= np.abs(bpm - prior) / prior < 0.08
    i = np.where(m)[0][np.argmax(ac[m])]
    a, b, c = ac[i - 1], ac[i], ac[i + 1]
    d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) else 0
    return 60 * fps / (i + d), ac[i] / (ac[0] + 1e-9)

g, _ = ac_tempo(on)
print(f"Global tempo: {g:.2f} BPM (searched {B_LO:.0f}-{B_HI:.0f}; if it feels double/half, rerun with another range)")
w, s = int(8 * fps), int(2 * fps); loc = []
for i in range(0, len(on) - w, s):
    seg = on[i:i + w]
    if seg.mean() < 0.15: continue
    b, conf = ac_tempo(seg, prior=g)
    if conf > 0.1: loc.append((i / fps, b))
loc = np.array(loc)
print("Local tempo per 20 s:")
for sec in range(0, int(dur), 20):
    m = (loc[:, 0] >= sec) & (loc[:, 0] < sec + 20)
    if m.any(): print(f"   {sec//60}:{sec%60:02d}  {np.median(loc[m,1]):7.2f} BPM")

# DP beat tracker (Ellis 2007) on the grid range, beats refined to the local onset peak
a0, a1 = int(g0 * fps), int(g1 * fps); o = on[a0:a1]
period = 60 * fps / g; n = len(o); sc = o.copy(); bk = -np.ones(n, int)
lo, hi = int(period * .8), int(period * 1.25)
for i in range(hi, n):
    pv = np.arange(i - hi, i - lo + 1); pen = -100 * np.log((i - pv) / period) ** 2
    j = np.argmax(sc[pv] + pen); sc[i] = o[i] + sc[pv][j] + pen[j]; bk[i] = pv[j]
i = np.argmax(sc[-hi:]) + n - hi; b = []
while i >= 0: b.append(i); i = bk[i]
b = np.array(b[::-1])
b = np.array([(k - 6 + np.argmax(o[k - 6:k + 7])) if 6 <= k < n - 7 else k for k in b]) / fps + g0
k = np.arange(len(b)); c = np.polyfit(k, b, 1); res = (b - np.polyval(c, k)) * 1000
print(f"\nBeat grid {g0:.0f}-{g1:.0f} s: {60/c[0]:.3f} BPM, {len(b)} beats; offset from a fixed grid: "
      f"rms {np.sqrt((res**2).mean()):.1f} ms, p95 {np.percentile(np.abs(res),95):.1f} ms, max {np.abs(res).max():.1f} ms")
for sec in range(int(g0), int(g1), 25):
    m = (b >= sec) & (b < sec + 25)
    if m.any(): print(f"   {sec//60}:{sec%60:02d}  mean offset {res[m].mean():+6.1f} ms  spread {res[m].std():5.1f} ms")
print("Guide: spread < ~20 ms = tight; mean offset moving > ~50 ms = drift you notice only against a DAW grid.")
