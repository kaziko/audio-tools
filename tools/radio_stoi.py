"""Intelligibility of radio lines against their clean voice: STOI (0..1, higher = easier to understand).
  <venv with pystoi>/bin/python -I tools/radio_stoi.py <clean.wav> <radio.ogg> [...]
The radio file's voice starts at radio_fx.PRE s; the clean voice is trimmed the same way radio_fx trims it.
Controls printed first: clean vs itself (must be 1.0), clean vs a shuffled copy (must be low)."""
import sys, subprocess, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import radio_fx as R
from pystoi import stoi
clean = R.load(sys.argv[1]); clean = R.trim(clean)
rng = np.random.default_rng(1)
shuf = clean.reshape(-1)[:len(clean) // 4800 * 4800].reshape(-1, 4800)[rng.permutation(len(clean) // 4800)].ravel()
print(f'control self {stoi(clean, clean, R.SR):.3f}; control shuffled 0.1 s blocks {stoi(clean[:len(shuf)], shuf, R.SR):.3f}')
for f in sys.argv[2:]:
    y = R.load(f)[int(R.PRE * R.SR):][:len(clean)]
    n = min(len(y), len(clean))
    print(f'{f}: STOI {stoi(clean[:n], y[:n], R.SR):.3f}')
