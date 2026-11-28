# Stems and mix fixes

Split a finished song into stems, find mix problems, and fix one part of the mix without touching the rest.

## Split

`.venv-stems/bin/python -I tools/split_stems.py <in.wav> <out_dir> [model=htdemucs_ft]`

- Writes `drums.wav`, `bass.wav`, `other.wav`, `vocals.wav` (32-bit float, same sample rate and sample count as the input).
- Prints how well the stems add back up to the mix (the residual). A stem split is never perfect: the fixes below
  add only the *change* of a stem to the original mix, so the residual never reaches the output.
- Runs on the CPU (Apple MPS failed with torch 2.5.1: "Output channels > 65536 not supported"). Set `DEMUCS_DEVICE=cuda`
  on an NVIDIA machine. The first run downloads the model.

## Find problems

`$PY -I tools/mix_scan.py <mix.wav> <stems_dir> <start_s> <end_s>`: for one section, the low-end stereo per stem
(wide bass smears and cancels on a phone), the octave balance of the mix and each stem (a dark mix shows a low
8–16 kHz octave), stem levels, and the low end lost in mono.

## Fixes (each: A/B preview first, then the user chooses)

| Problem | Tool | Example |
|---|---|---|
| Weak drum hits | `punch.py` with the drums stem | `punch.py mix.wav out_f32.wav 4 2 6 stems/drums.wav` |
| Wide or out-of-phase bass | `mono_bass.py` | `mono_bass.py mix.wav out_f32.wav 120` |
| Dark, dull mix | `brighten.py` on the other + drums stems | `brighten.py mix.wav out_f32.wav 3000 6 -18 dip=200:500:-3 stems/other.wav stems/drums.wav` |

- `punch.py` prints boosts per second for each band: compare with the beat rate (BPM / 60). Far more boosts than beats
  means it reacts to other sounds too.
- `brighten.py` prints the octave change: check that it matches what was asked for.
- Keep vocals out of brighten and punch unless the user asks: consonants get harsh fast.
- Chain the fixes on 32-bit float files (`*_f32.wav`), and master only at the end (`game_master.py` or `remaster.md`).
- Make a "mild" and a "strong" version of a fix and one preview with both: it is the fastest way for the user to choose.
