# Cut a seamless whole-file loop from a song.
# usage: python3 -I tools/make_loop.py <in> <out_f32.wav> <start_s> <end_s> [pre_s=0.4] [fade_s=0.05]
#   start_s, end_s: hits from loop_find.py (each is snapped to the real transient within +-60 ms).
#   Write @61.039 to use a time exactly (no snap): for a dense mix where the snap picks the wrong
#   transient. Find the hit in a 2 ms level table of the >3 kHz band (see docs/game-music.md).
#   The loop is [start, end). The last fade_s of the old bar fades to zero (no click at the wrap),
#   and the pre_s of audio just before the first hit (a swell, a pickup) is added on top of the loop end,
#   so each repeat leads into the first hit the way the song does.
# Prints the snapped times, the loop length, and the jump at the wrap.
import sys, subprocess, numpy as np

src, out = sys.argv[1], sys.argv[2]
a_s, a_e = sys.argv[3], sys.argv[4]
pre = float(sys.argv[5]) if len(sys.argv) > 5 else 0.4
fade = float(sys.argv[6]) if len(sys.argv) > 6 else 0.05
sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip())
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "2", "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)

from scipy import signal
mono = x.mean(1)
hf = signal.sosfiltfilt(signal.butter(4, 3000, "highpass", fs=sr, output="sos"), mono)

def snap(arg, win=0.06):
    if arg.startswith("@"):
        t = float(arg[1:]); print(f"  hit {t:.4f} s (exact, not snapped)"); return int(round(t * sr)) - int(0.003 * sr)
    t = float(arg)
    # the sample where the 5 ms level rises most in 10 ms (dB), full band or >3 kHz (a crash or hi-hat
    # marks the downbeat when the low end is dense); 3 ms earlier so the attack is kept whole
    a, b = int((t - win) * sr), int((t + win) * sr)
    n = sr // 200; best = (-1e9, 0, "")
    for name, sig in (("full", mono), (">3k", hf)):
        env = 10 * np.log10(np.convolve(sig[a:b] ** 2, np.ones(n) / n, "same") + 1e-12)
        rise = env[2 * n:] - env[:-2 * n]
        i = int(np.argmax(rise))
        if rise[i] > best[0]: best = (rise[i], a + n + i, name)
    print(f"  hit near {t:.3f} s: {best[1]/sr:.4f} s, rise {best[0]:.1f} dB in band {best[2]}")
    return best[1] - int(0.003 * sr)

s, e = snap(a_s), snap(a_e)
P, F = int(pre * sr), int(fade * sr)
assert s - P >= 0, "pre_s reaches before the file start"
assert P >= F, "pre_s must be >= fade_s"
y = x[s:e].copy()
y[-F:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, F)))[:, None]
y[-P:] += x[s - P:s]
y.astype(np.float32).tofile(out + ".raw")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", out + ".raw",
                "-c:a", "pcm_f32le", out], check=True)
subprocess.run(["rm", out + ".raw"], check=True)

d = np.abs(np.diff(y, axis=0)).max(1)
wrap = np.abs(y[0] - y[-1]).max()
print(f"cut at {s/sr:.4f} s and {e/sr:.4f} s (3 ms before each hit)")
print(f"loop length {len(y)} samples = {len(y)/sr:.4f} s at {sr} Hz; pre {pre} s, fade {fade} s")
print(f"jump at the wrap {wrap:.5f}; inside the loop: median {np.median(d):.5f}, p99.9 {np.percentile(d, 99.9):.5f}")
print(f"peak {20*np.log10(np.abs(y).max()):.2f} dBFS -> {out}")
