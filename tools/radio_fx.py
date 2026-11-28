"""Military radio effect for a clean voice line. Same input, same output: no randomness without a seed.

  python3 -I tools/radio_fx.py <clean voice file> <out_dir> <style> [lufs]

style:
  clear    a good link: band 300-3000 Hz with a 'honk' at 1.8 kHz, a fast compressor, light grit (tanh),
           a soft hiss while the key is down, a squelch click at the start and a 'kssh' tail at the end
  damaged  a far, bad link: band 400-2600 Hz, more grit, 8 kHz digital crunch (mu-law 8 bit), louder hiss,
           crackle, and short dropouts (the voice dips, the hiss rises). Dropout places come from a seed made
           from the file name, so a rebuild gives the same file

Writes <out_dir>/<name>-<style>.wav (float, 48 kHz mono) and .ogg (Opus 64 kb/s), at `lufs` (default -16)
with a true peak at or under -1 dBTP, and prints one JSON line of checks: length, LUFS, true peak, the share
of power outside 250-3500 Hz, the voice's start in the output (s), the dropouts (s).
"""
import json
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import scipy.io.wavfile as wavfile
import scipy.signal as sg

SR = 48000
STYLES = {
    'clear':   dict(hp=300, lp=3000, honk=(1800, 4.0, 1.2), drive=2.0, crush=False, hiss_db=-40, crackle=0.0,
                    drops=0.0, squelch_db=-22, tail=0.16),
    'damaged': dict(hp=400, lp=2600, honk=(1600, 6.0, 1.5), drive=4.0, crush=True, hiss_db=-30, crackle=6.0,
                    drops=0.45, squelch_db=-18, tail=0.22),
}
PRE, POST = 0.12, 0.05      # s: the key is down this long before the voice, and after it (before the tail)


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype='<f4').astype(np.float64)


def trim(x, db=-50, keep=0.03):
    """Cut leading and trailing silence (below db of the peak), keeping `keep` s each side."""
    e = np.abs(x) > np.abs(x).max() * 10 ** (db / 20)
    i = np.flatnonzero(e)
    a, b = max(0, i[0] - int(keep * SR)), min(len(x), i[-1] + int(keep * SR))
    return x[a:b]


def peak_sos(f0, gain_db, q):
    A = 10 ** (gain_db / 40); w = 2 * np.pi * f0 / SR; al = np.sin(w) / (2 * q); c = np.cos(w)
    b = [1 + al * A, -2 * c, 1 - al * A]; a = [1 + al / A, -2 * c, 1 - al / A]
    return np.array([b + a]) / a[0]


def band(x, s):
    sos = np.vstack([sg.butter(4, s['hp'], 'highpass', fs=SR, output='sos'),
                     sg.butter(4, s['lp'], 'lowpass', fs=SR, output='sos'), peak_sos(*s['honk'])])
    return sg.sosfilt(sos, x)


def compress(x, thr_db=-26, ratio=4.0, att=0.003, rel=0.08):
    """Feed-forward compressor on a smoothed level (dB), then makeup back to the input's peak."""
    lvl = 20 * np.log10(np.abs(x) + 1e-9)
    over = np.maximum(0, lvl - thr_db); want = -over * (1 - 1 / ratio)
    g = np.empty_like(want); a_c, r_c = np.exp(-1 / (att * SR)), np.exp(-1 / (rel * SR)); cur = 0.0
    for i, v in enumerate(want):
        k = a_c if v < cur else r_c
        cur = k * cur + (1 - k) * v; g[i] = cur
    y = x * 10 ** (g / 20)
    return y * (np.abs(x).max() / (np.abs(y).max() + 1e-12))


def grit(x, drive):
    y = np.tanh(drive * (x + 0.08 * x * x))          # a little asymmetric: odd and even harmonics
    return sg.sosfilt(sg.butter(1, 80, 'highpass', fs=SR, output='sos'), y)   # the asymmetry's DC out


def crush(x):
    """8 kHz, 8-bit mu-law: the crunch of a cheap digital link."""
    h = SR // 8000
    held = np.repeat(x[::h], h)[:len(x)]
    mu = 255.0; c = np.sign(held) * np.log1p(mu * np.abs(np.clip(held, -1, 1))) / np.log1p(mu)
    c = np.round(c * 127) / 127
    return np.sign(c) * np.expm1(np.abs(c) * np.log1p(mu)) / mu


def noise(n, rng, s):
    return band(rng.standard_normal(n), s) * 0.25


def main():
    src, out, style = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    target = float(sys.argv[4]) if len(sys.argv) > 4 else -16.0
    s = STYLES[style]
    name = Path(src).stem
    rng = np.random.default_rng(zlib.crc32(f'{name}/{style}'.encode()))
    v = trim(load(src))
    v = v / np.abs(v).max()
    # the voice through the radio
    y = band(v, s)
    y = compress(y)
    y = grit(y / np.abs(y).max() * 0.9, s['drive'])
    if s['crush']:
        y = crush(y / np.abs(y).max() * 0.95)
    y = band(y, s)                                     # the speaker: the grit's harmonics are band-limited again
    y /= np.abs(y).max()
    # dropouts: the voice dips by 18 dB for 40-120 ms, about `drops` times a second, and the hiss rises there
    dips = np.ones(len(y)); drop_at = []
    t = 0.4
    while s['drops'] > 0:
        t += rng.exponential(1 / s['drops'])
        if t > len(y) / SR - 0.3:
            break
        d = rng.uniform(0.04, 0.12); a, b = int(t * SR), int((t + d) * SR); f = int(0.006 * SR)
        env = np.ones(b - a) * 10 ** (-18 / 20); env[:f] = np.linspace(1, env[f], f); env[-f:] = np.linspace(env[f], 1, f)
        dips[a:b] = np.minimum(dips[a:b], env); drop_at.append(round(t, 3)); t += d
    y *= dips
    # the transmission: key down PRE s before the voice, the voice, POST s, then the squelch tail
    pre, post, tail = int(PRE * SR), int(POST * SR), int(s['tail'] * SR)
    n = pre + len(y) + post + tail
    out_sig = np.zeros(n)
    out_sig[pre:pre + len(y)] = y
    hiss = noise(n, rng, s) * 10 ** (s['hiss_db'] / 20) / 0.25
    open_ = np.ones(n); open_[-tail:] = 0
    hiss *= open_
    hiss[pre:pre + len(y)] *= 1 + (1 - dips) * 4                  # a dropout lets the hiss through
    # crackle: short clicks, `crackle` a second, while the key is down
    if s['crackle'] > 0:
        k = rng.poisson(s['crackle'] * (n - tail) / SR)
        for at in rng.integers(0, n - tail - 200, k):
            out_sig[at:at + 48] += band(rng.standard_normal(48) * np.hanning(48), s)[:48] * rng.uniform(0.1, 0.35)
    # squelch: a click when the key goes down, and the 'kssh' of the open channel when it is let go
    click = np.zeros(int(0.02 * SR)); click[:24] = np.hanning(48)[24:] * 0.8
    out_sig[:len(click)] += band(click, s) * 10 ** ((s['squelch_db'] + 10) / 20)
    ks = band(rng.standard_normal(tail), s) * np.exp(-np.linspace(0, 5, tail))
    ks[:int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    out_sig[-tail:] += ks / np.abs(ks).max() * 10 ** (s['squelch_db'] / 20)
    out_sig += hiss
    out_sig[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    # loudness: gain to `target` LUFS, a peak limiter at -1.5 dB (4x oversampled), again until it holds
    raw = out_sig.copy(); lim = {}; g_db = 0.0
    for _ in range(4):
        i, tp = measure(out_sig)
        g_db += target - i
        out_sig, lim = limit(raw * 10 ** (g_db / 20), -1.5)
    i, tp = measure(out_sig)
    if tp > -1.0:
        out_sig *= 10 ** ((-1.0 - tp) / 20); i, tp = measure(out_sig)
    out.mkdir(parents=True, exist_ok=True)
    wav, ogg = out / f'{name}-{style}.wav', out / f'{name}-{style}.ogg'
    wavfile.write(wav, SR, out_sig.astype(np.float32))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-c:a', 'libopus', '-b:a', '64k', '-ac', '1', str(ogg)], check=True)
    f, P = sg.welch(out_sig, SR, nperseg=4096)
    outside = float(P[(f < 250) | (f > 3500)].sum() / P.sum() * 100)
    print(json.dumps({'file': str(ogg), 'style': style, 'len_s': round(n / SR, 3), 'lufs': i, 'true_peak': tp, 'limiter': lim,
                      'pct_outside_250_3500': round(outside, 2), 'voice_starts_s': PRE, 'dropouts_s': drop_at}))


def limit(x, ceil_db, look=0.002, rel=0.06):
    """Lookahead peak limiter: the gain reaches its cut `look` s before a peak and comes back over `rel` s.
    Peaks are read 4x oversampled, so peaks between samples count. Returns the output and its cuts: the deepest (dB, at s) and the share of time cut by more than 3 dB."""
    from numpy.lib.stride_tricks import sliding_window_view
    ceil = 10 ** (ceil_db / 20)
    pk = np.abs(sg.resample_poly(x, 4, 1))[:4 * len(x)].reshape(-1, 4).max(axis=1)
    need = np.minimum(1.0, ceil / np.maximum(pk, 1e-12))
    L = int(look * SR)
    hold = sliding_window_view(np.pad(need, (L, L), constant_values=1.0), 2 * L + 1).min(axis=1)
    g = np.empty_like(hold); cur = 1.0; r = np.exp(-1 / (rel * SR))
    for i, v in enumerate(hold):
        cur = v if v < cur else r * cur + (1 - r) * v
        g[i] = cur
    gd = 20 * np.log10(g)
    return x * g, {'max_cut_db': round(float(gd.min()), 2), 'at_s': round(float(np.argmin(gd) / SR), 3),
                   'pct_time_cut_over_3db': round(float(np.mean(gd < -3) * 100), 2)}


def measure(x):
    e = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-',
                        '-af', 'ebur128=peak=true', '-f', 'null', '-'], input=x.astype('<f4').tobytes(),
                       capture_output=True, check=True).stderr.decode()
    t = e[e.rfind('Summary:'):]
    return float(t.split('I:')[1].split('LUFS')[0]), float(t.split('Peak:')[1].split('dBFS')[0])


if __name__ == '__main__':
    main()
