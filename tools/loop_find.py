# Find loop points for a game track: music start, fade-out start, and the best loop end.
# usage: python3 -I tools/loop_find.py <file> [bpm] [top_n]
#   loop end candidates: the last 30 s before the fade-out (or the second half, if that is later)
#   bpm: the beat you hear (default: estimated, 65-135 range). The loop length is a whole number of beats.
# The loop is [start, end): start = first hit of the music, end = a hit later in the song whose next
# bar sounds most like the first bar. make_loop.py cuts there and fades the old tail into the new start.
import sys, subprocess, numpy as np
from scipy import signal

path = sys.argv[1]
top_n = int(sys.argv[3]) if len(sys.argv) > 3 else 8
sr = 48000
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).astype(np.float64)
dur = len(x) / sr
hop = 240; fps = sr / hop

# level per 10 ms frame (dB)
fr = x[: len(x) // hop * hop].reshape(-1, hop)
lev = 10 * np.log10((fr ** 2).mean(1) + 1e-12)
loud = np.percentile(lev, 75)

# music start: first frame within 12 dB of the loud level that stays there for 0.5 s (skips small blips)
sus = signal.convolve(lev > loud - 12, np.ones(50) / 50, "full")[49:len(lev) + 49]
i0 = int(np.argmax((lev > loud - 12) & (sus > 0.8)))
# fade start: the last point where the 1 s level is within 3 dB of the median of the 20 s before it
lev1 = 10 * np.log10(signal.convolve((fr ** 2).mean(1), np.ones(100) / 100, "same") + 1e-12)
ref = np.median(lev1[max(0, len(lev1) - 2500): len(lev1) - 500])
above = np.where(lev1 > ref - 3)[0]
fade = above[-1] / fps

# onset strength (spectral flux)
_, _, Z = signal.stft(x, sr, nperseg=2048, noverlap=2048 - hop, boundary=None)
L = np.log1p(1000 * np.abs(Z))
on = np.maximum(L[:, 1:] - L[:, :-1], 0).sum(0)
on = np.maximum(on - signal.medfilt(on, 61), 0); on /= on.std() + 1e-9

def peak_near(t, win=0.06):
    a, b = int((t - win) * fps), int((t + win) * fps)
    a = max(a, 0); return (a + int(np.argmax(on[a:b]))) / fps

start = peak_near(i0 / fps + 0.03, 0.08)

if len(sys.argv) > 2:
    bpm = float(sys.argv[2])
else:
    e = on - on.mean(); ac = np.correlate(e, e, "full")[len(e) - 1:]
    lag_bpm = 60 * fps / np.maximum(np.arange(len(ac)), 1)
    m = (lag_bpm >= 65) & (lag_bpm <= 135); bpm = lag_bpm[np.where(m)[0][np.argmax(ac[m])]]
beat = 60 / bpm; bar = 4 * beat

# features: 24-band log spectrum (100 Hz - 8 kHz), frame-wise
f = np.linspace(0, sr / 2, Z.shape[0])
edges = np.geomspace(100, 8000, 25)
F = np.stack([np.abs(Z[(f >= edges[k]) & (f < edges[k + 1])]).mean(0) for k in range(24)])
F = np.log(F + 1e-6)

def win(t, n=bar):
    a = int(t * fps); return F[:, a: a + int(n * fps)]

def sim(a, b):
    a = a - a.mean(1, keepdims=True); b = b - b.mean(1, keepdims=True)
    return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))

head = win(start)
# keep most of the song: the loop end is in the last 30 s before the fade (or the second half if shorter)
min_end = max(start + 4 * bar, fade - 30, start + (fade - start) / 2)
xfade = 0.5  # the tail after the loop end must be before the fade
cands = []
k = 1
while True:
    t = start + k * beat
    if t + bar > fade: break
    if t > min_end:
        te = peak_near(t)
        cands.append((sim(win(te), head), k, te, (te - start) / beat))
    k += 1
cands.sort(reverse=True)

print(f"File: {path}  ({dur:.2f} s)")
print(f"Music start (first hit): {start:.3f} s   (level before it: {lev[:max(i0,1)].max():.1f} dB, loud level {loud:.1f} dB)")
print(f"Fade-out starts: ~{fade:.2f} s   (1 s level drops 3 dB below the level before it)")
print(f"Tempo used: {bpm:.2f} BPM, beat {beat*1000:.1f} ms, bar (4 beats) {bar:.3f} s")
print(f"\nBest loop ends (similarity of the next bar to the first bar; 1 = same):")
print(f"  {'end s':>8} {'beats':>7} {'bars':>6} {'sim':>6}  loop length")
for s, k, te, nb in cands[:top_n]:
    print(f"  {te:8.3f} {nb:7.2f} {nb/4:6.2f} {s:6.3f}  {te-start:.3f} s")
print(f"candidates scored: {len(cands)}")
