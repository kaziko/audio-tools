"""Target-lock (lock-on) sound, made in code (no samples). Same input, same output: the click noise is seeded.

  python3 -I tools/lock_sfx.py <out_dir> <base_hz> [name] [total_s] [noclick]

Without total_s: the short layout below (2.539 s). With total_s: the long layout, whole file exactly total_s:
  - seek: beeps from 0.32 s apart down to 0.06 s apart, smooth speed-up over the seek time, in three stages:
    the pitch steps up 1 semitone at 1/3 and at 2/3 of the seek
  - lock: 2.8 s steady tone, 3 semitones above the base, 7 Hz shimmer; click 40 ms after it, 0.25 s tail
  - noclick: same seek beeps; no click, no tail: the lock tone runs to the end of the file (3.09 s at 8.754)

Options (anywhere after the positional arguments):
  --lock=S          lock tone length in s (long layout); the seek fills the rest of total_s
  --texture=chord   each beep is a chord, not one note: a buzzy low voice a fourth below the base (FM, 45 Hz,
                    index 1.2), the base pulse, a high voice at 1.777x the base, then soft saturation (tanh, run at
                    4x sample rate so no aliasing) that adds mix tones between the voices. Band 300-6000 Hz
  --beep-wav=PATH --beep-at=S --beep-len=S
                    each tick is one recorded beep: PATH from S s, S s long (+10 ms before, +15 ms after),
                    mono (L+R)/2, 48 kHz, high-pass 550 Hz (takes out low noise under it). base_hz sets the pitch:
                    the beep is resampled by base_hz / its own measured pitch (a tape-speed shift). The lock tone is
                    the same beep, the last 0.10 s of its steady part looped (lag 0.03-0.07 s at best match, 4 ms crossfades). Band 400-10000 Hz

Pattern (a common one in films and games): short "seek" beeps that speed up, a steady "lock" tone, then a small
"click" that says the lock is complete (the weapon can fire). Our own tone colour and timing:
  - beep: a band-limited pulse wave (duty 0.3) plus a quiet fifth above it, 400-6000 Hz band
  - seek: 13 beeps, gap 0.20 s down to about 0.065 s, pitch rises 1 semitone over the seek
  - lock: 0.85 s steady tone, 2 semitones above the base, with a slow 7 Hz shimmer (+-0.6 dB)
  - click: 1.5 ms noise snap (high-passed), 2.6 kHz "tick" (6 ms), 150 Hz thump (25 ms), 40 ms after the lock tone

Writes <out_dir>/<name>_full_f32.wav (seek + lock + click) and <out_dir>/<name>_click_f32.wav (click alone),
48 kHz mono float, peak 0.5 (level them with game_master.py). Prints one JSON line: beep times, lengths.
"""
import sys, os, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt, resample_poly

SR = 48000
opts = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--"))
assert set(opts) <= {"lock", "texture", "beep-wav", "beep-at", "beep-len"}, f"unknown option: {opts}"
sample = "beep-wav" in opts
assert not sample or {"beep-at", "beep-len"} <= set(opts), "--beep-wav needs --beep-at and --beep-len"
assert opts.get("texture", "pulse") in ("pulse", "chord"), "texture must be pulse or chord"
chord = opts.get("texture") == "chord"
lock_opt = float(opts["lock"]) if "lock" in opts else None
sys.argv = [a for a in sys.argv if not a.startswith("--")]
out_dir, base = sys.argv[1], float(sys.argv[2])
name = sys.argv[3] if len(sys.argv) > 3 else f"lock_{int(base)}"
total_s = float(sys.argv[4]) if len(sys.argv) > 4 else None
noclick = len(sys.argv) > 5 and sys.argv[5] == "noclick"
assert len(sys.argv) <= 5 or noclick, "5th argument must be 'noclick'"
os.makedirs(out_dir, exist_ok=True)


def env(n, att=0.003, rel=0.008):
    e = np.ones(n)
    a, r = min(int(att * SR), n // 2), min(int(rel * SR), n // 2)
    e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    e[n - r:] = np.cos(np.linspace(0, np.pi / 2, r)) ** 2
    return e


def pulse(f, n, duty=0.3, phase0=0.0):
    t = np.arange(n) / SR
    y = np.zeros(n)
    k = 1
    while k * f < 10000:  # band-limited: no harmonic above 10 kHz, so no aliasing
        y += np.sin(np.pi * k * duty) / k * np.sin(2 * np.pi * k * f * t + phase0)
        k += 1
    return y / np.max(np.abs(y))


def load_beep():
    from fractions import Fraction
    x, sr = sf.read(opts["beep-wav"], always_2d=True)
    m = x.mean(axis=1)
    at, ln = float(opts["beep-at"]), float(opts["beep-len"])
    seg = m[int(round((at - 0.010) * sr)):int(round((at + ln + 0.015) * sr))]
    fr = Fraction(SR, sr)
    seg = resample_poly(seg, fr.numerator, fr.denominator)
    seg = sosfiltfilt(butter(4, 550, "highpass", fs=SR, output="sos"), seg)
    seg = seg * env(len(seg), 0.002, 0.002)
    on = int(0.010 * SR)
    sus = seg[on + int(0.05 * SR):on + int((ln - 0.03) * SR)]
    w = np.hanning(len(sus))
    sp = np.abs(np.fft.rfft(sus * w, 1 << 20))
    fq = np.fft.rfftfreq(1 << 20, 1 / SR)
    k = np.argmax(sp * (fq > 200))
    a_, b_, c_ = np.log(sp[k - 1:k + 2])
    f0 = (k + 0.5 * (a_ - c_) / (a_ - 2 * b_ + c_)) * (fq[1])  # parabolic peak
    # loop: the last 0.10 s of the steady part (a recorded beep can drift in pitch; its end drifts least)
    ls = on + int((ln - 0.03 - 0.10) * SR)
    tail = seg[ls:on + int((ln - 0.03) * SR)]
    lo_l, hi_l = int(0.03 * SR), int(0.07 * SR)
    ac = [np.dot(tail[:len(tail) - L], tail[L:]) / np.sqrt(np.dot(tail[:len(tail) - L], tail[:len(tail) - L]) * np.dot(tail[L:], tail[L:]))
          for L in range(lo_l, hi_l)]
    L = lo_l + int(np.argmax(ac))
    return seg / np.max(np.abs(seg)), on, ls, f0, L, float(np.max(ac))


def shift(y, ratio):
    from fractions import Fraction
    fr = Fraction(1 / ratio).limit_denominator(400)  # pitch up by ratio = play faster = fewer samples
    return resample_poly(y, fr.numerator, fr.denominator)


if sample:
    SEG, ON, LS, F0, LOOP, LOOP_CORR = load_beep()


def beep(f, dur):
    n = int(dur * SR)
    if sample:
        y = shift(SEG, f / F0)[:n]
        assert len(y) == n, f"beep too short for {dur} s"
        return y * env(n)
    if chord:
        t = np.arange(n) / SR
        low = np.sin(2 * np.pi * 0.75 * f * t + 1.2 * np.sin(2 * np.pi * 45 * t))
        high = np.sin(2 * np.pi * 1.777 * f * t)
        y = 0.9 * low + 0.8 * pulse(f, n) + 0.45 * high
        y = y / np.max(np.abs(y))
        up = resample_poly(y, 4, 1)
        y = resample_poly(np.tanh(1.8 * up) / np.tanh(1.8), 1, 4)[:n]
    else:
        y = pulse(f, n) + 0.25 * pulse(f * 1.5, n, duty=0.5)
    return y * env(n)


def band(y, lo=None, hi=None):
    lo = lo or (300 if chord else 400)
    hi = hi or (10000 if sample else 6000)
    return sosfiltfilt(butter(2, [lo, hi], "bandpass", fs=SR, output="sos"), y)


# seek beeps
if total_s is None:
    times, gap, t = [], 0.20, 0.0
    for i in range(13):
        times.append(round(t, 4))
        t += gap
        gap = max(gap * 0.88, 0.065)
    seek_end = t
    lock_f = base * 2 ** (2 / 12)
    lock_dur = 0.85
    pitch = [base * 2 ** ((i / 12) / 12) for i in range(13)]  # +1 semitone over the 13 beeps
else:
    lock_dur = lock_opt or 2.8
    seek_end = total_s - lock_dur if (noclick and lock_opt) else total_s - 0.25 - 0.04 - lock_dur
    g0, g1, times, t = 0.32, 0.06, [], 0.0
    while True:
        gap = g0 * (g1 / g0) ** (t / seek_end)  # smooth speed-up in time
        if t + gap > seek_end + 1e-9:
            break
        times.append(round(t, 4))
        t += gap
    lock_f = base * 2 ** (3 / 12)
    pitch = [base * 2 ** (min(int(3 * t0 / seek_end), 2) / 12) for t0 in times]
    if noclick and not lock_opt:
        lock_dur = total_s - seek_end  # seek unchanged; the tone fills the time the click and tail had
click_at = None if noclick else seek_end + lock_dur + 0.04
total = total_s if noclick else click_at + 0.25
y = np.zeros(int(round(total * SR)) if total_s else int(total * SR))  # the short layout keeps int() so its files rebuild the same
for i, t0 in enumerate(times):
    f = pitch[i]
    nxt = times[i + 1] if i + 1 < len(times) else seek_end
    g = min(0.085 if total_s else 0.075, 0.55 * (nxt - t0) if total_s else 0.55 * (nxt - t0 if i + 1 < len(times) else 0.075))
    b = beep(f, g)
    s = int(t0 * SR)
    y[s:s + len(b)] += b

# lock tone
n = int(lock_dur * SR)
tt = np.arange(n) / SR
if sample:
    ratio = lock_f / F0
    need = int(lock_dur * ratio * SR) + SR // 10
    xf = int(0.004 * SR)
    sus = SEG[LS:]
    out = SEG[:LS].copy()
    piece = sus[:LOOP + xf]
    ramp = np.linspace(0, 1, xf)
    out = np.concatenate([out, piece])
    while len(out) < need:
        out[-xf:] = out[-xf:] * (1 - ramp) + piece[:xf] * ramp
        out = np.concatenate([out, piece[xf:]])
    lk_raw = shift(out, ratio)[:n]
    lk = lk_raw * env(n, 0.004, 0.02)
else:
    lk = beep(lock_f, lock_dur) * env(n, 0.004, 0.02)
lk = lk * (10 ** (0.6 * np.sin(2 * np.pi * 7 * tt) / 20))
s = int(seek_end * SR)
y[s:s + n] += lk
y = band(y)


def click():
    rng = np.random.default_rng(20261128)
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    snap = rng.standard_normal(n) * np.exp(-t / 0.0015)
    snap = sosfiltfilt(butter(2, 2000, "highpass", fs=SR, output="sos"), snap)
    tick = np.sin(2 * np.pi * 2600 * t) * np.exp(-t / 0.006)
    thump = np.sin(2 * np.pi * 150 * t) * np.exp(-t / 0.025) * env(n, 0.001, 0.01)
    c = 0.6 * snap / np.max(np.abs(snap)) + 0.5 * tick + 0.35 * thump
    return c * env(n, 0.0003, 0.02)


c = click()
if not noclick:
    s = int(click_at * SR)
    y[s:s + len(c)] += 0.9 * c / np.max(np.abs(c)) * np.max(np.abs(y))
y = 0.5 * y / np.max(np.abs(y))
c = 0.5 * c / np.max(np.abs(c))
full = f"{out_dir}/{name}_full_f32.wav"
clk = f"{out_dir}/{name}_click_f32.wav"
for f in (full,) if noclick else (full, clk):
    assert not os.path.exists(f), f"{f} exists"
sf.write(full, y.astype(np.float32), SR, subtype="FLOAT")
if not noclick:
    sf.write(clk, c.astype(np.float32), SR, subtype="FLOAT")
print(json.dumps({"name": name, "base_hz": base, "texture": f"sample {opts['beep-wav']} @{opts['beep-at']} s" if sample else ("chord" if chord else "pulse"),
                  **({"beep_f0_hz": round(F0, 2), "loop_samples": LOOP, "loop_corr": round(LOOP_CORR, 5)} if sample else {}), "lock_hz": round(lock_f, 1), "beeps": times,
                  "seek_end_s": round(seek_end, 3), "lock_s": round(lock_dur, 3), "click_at_s": click_at and round(click_at, 3),
                  "n_beeps": len(times), "full_s": round(len(y) / SR, 4), "click_s": round(len(c) / SR, 3)}))
