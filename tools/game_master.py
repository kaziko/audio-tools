# Level a game track to a loudness target and write the game files.
# usage: python3 -I tools/game_master.py <in_f32.wav> <out_dir> <name> [target_lufs=-16] [ceiling_dbtp=-1.0] [ogg_q=6]
# Writes <out_dir>/<name>_master.wav (24-bit) and <out_dir>/<name>.ogg (Vorbis, oggenc).
# Step 1: one plain gain to the target. Step 2, only when the true peak is then above the ceiling:
# a limiter at 4x sample rate. Step 3: measure both outputs and fail if a target is missed.
# The OGG is checked after decoding: lossy encoding raises peaks, and the sample count must match (gapless loop).
# Both outputs must also line up with the input to the sample (lag 0): the limiter runs with latency=1.
import sys, subprocess, re, os, numpy as np

src, out_dir, name = sys.argv[1], sys.argv[2], sys.argv[3]
target = float(sys.argv[4]) if len(sys.argv) > 4 else -16.0
ceil = float(sys.argv[5]) if len(sys.argv) > 5 else -1.0
q = sys.argv[6] if len(sys.argv) > 6 else "6"
os.makedirs(out_dir, exist_ok=True)
wav, ogg = f"{out_dir}/{name}_master.wav", f"{out_dir}/{name}.ogg"
for f in (wav, ogg):
    assert not os.path.exists(f), f"{f} exists: back it up and remove it first"
tmp = f"{out_dir}/.{name}_tmp_f32.wav"

def measure(f):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    summ = e[e.rindex("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1))
    lra = float(re.search(r"LRA:\s+(-?[\d.]+) LU", summ).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.inf]+) dBFS", summ).group(1))
    return i, lra, tp

def samples(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-ac", "1", "-"], capture_output=True, check=True).stdout
    return len(raw) // 4

def mono(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-ac", "1", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)

def lag_vs_src(f):
    # Time shift of an output against the input, in samples (0 = in place). A limiter without delay
    # compensation shifted a master by its attack time (240 samples at 5 ms): that breaks a loop.
    a, b = mono(src), mono(f)
    n = min(len(a), len(b), 1 << 21)          # first ~44 s is plenty
    A, B = np.fft.rfft(a[:n], 2 * n), np.fft.rfft(b[:n], 2 * n)
    c = np.fft.irfft(B * np.conj(A), 2 * n)
    k = int(np.argmax(c))
    return k if k < n else k - 2 * n

def run(cmd):
    subprocess.run(cmd, check=True)

i0, lra0, tp0 = measure(src)
gain = target - i0
print(f"in : I {i0:.1f} LUFS, LRA {lra0:.1f} LU, true peak {tp0:.1f} dBTP -> gain {gain:+.2f} dB")
run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", f"volume={gain:.3f}dB", "-c:a", "pcm_f32le", tmp])
i1, lra1, tp1 = measure(tmp)
limited = False
if tp1 > ceil - 0.3:   # 0.3 dB room for the OGG encoder
    limited = True
    lim = 10 ** ((ceil - 0.5) / 20)
    sr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip()
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
         f"volume={gain:.3f}dB,aresample={int(sr)*4},alimiter=limit={lim:.4f}:level=disabled:attack=5:release=80:latency=1,"
         f"aresample={sr}", "-c:a", "pcm_f32le", tmp])
    i1, lra1, tp1 = measure(tmp)
    print(f"limiter on (true peak was above {ceil - 0.3:.1f}): I {i1:.1f}, true peak {tp1:.1f}")
run(["ffmpeg", "-v", "error", "-i", tmp, "-c:a", "pcm_s24le", wav])
run(["oggenc", "-Q", "-q", q, "-o", ogg, tmp])
os.remove(tmp)

ok = True
n_src = samples(src)
for f in (wav, ogg):
    i, lra, tp = measure(f); n = samples(f)
    bad = []
    if abs(i - target) > 0.5: bad.append("loudness")
    if tp > ceil: bad.append("true peak")
    if n != n_src: bad.append(f"length {n} != {n_src} samples")
    lag = lag_vs_src(f)
    if lag != 0: bad.append(f"shifted {lag} samples against the input")
    ok &= not bad
    print(f"out: {f}: I {i:.1f} LUFS, LRA {lra:.1f} LU, true peak {tp:.1f} dBTP, {n} samples, lag {lag}  {'OK' if not bad else 'FAIL: ' + ', '.join(bad)}")
print(f"limiter used: {'yes' if limited else 'no'}; result: {'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
