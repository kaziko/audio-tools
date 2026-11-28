# Tools

Run Python tools with `.venv/bin/python -I tools/<tool>.py ...` (below: `$PY`). They need numpy, scipy and soundfile,
plus `ffmpeg`, `sox` and `oggenc` on the PATH. Each tool's header comment has the full details.

## Measure and check

| Tool | What it does |
|---|---|
| `bash tools/measure.sh <file>` | Loudness (LUFS), true peak, LRA, clipping, real file format |
| `$PY -I tools/hf_check.py <file>` | High end: cut-off, tones, hiss, noise-likeness, band copying, stereo width, flicker, transient smear |
| `$PY -I tools/tempo_check.py <file> [start end [bpm_lo bpm_hi]]` | Global and local BPM, beat jitter, drift from a fixed grid |
| `$PY -I tools/onset_scan.py <file> <start> <end> [top_n]` | Loudest voice moments in a range: region, click, 700–1500 Hz "honk" |
| `$PY -I tools/diff_regions.py <old> <new>` | Where two versions differ (proves only the intended spots changed). Resamples to 44.1 kHz: use only on files with the same start |

## Repair and mix

| Tool | What it does |
|---|---|
| `$PY -I tools/soften_spots.py <in> <out_f32.wav> <mode> spot...` | Lower a band at short spots with smooth fades (`high:200`, `band:650:1300`, `low:120`) |
| `.venv-stems/bin/python -I tools/split_stems.py <in.wav> <out_dir> [model]` | Demucs stems (drums, bass, other, vocals), same rate and length as the input. CPU by default (`DEMUCS_DEVICE` to change; Apple MPS failed with torch 2.5.1) |
| `$PY -I tools/punch.py <in.wav> <out_f32.wav> [low_db] [mid_db] [max_db] [drums.wav]` | Drum punch (transient shaper). With a drums stem: out = mix + (shaped drums − drums). Prints boosts/s: compare with the beat rate |
| `$PY -I tools/mono_bass.py <in.wav> <out_f32.wav> [hz]` | Low end mono below `hz` (default 120); above it the output equals the input |
| `$PY -I tools/mix_scan.py <mix.wav> <stems_dir> <start> <end>` | Mix problems in one section: low-end stereo per stem, octave balance, stem levels, mono loss |
| `$PY -I tools/brighten.py <mix.wav> <out_f32.wav> <shelf_hz> <shelf_db> <excite_db\|off> [dip=lo:hi:db] [stem.wav ...]` | Zero-phase high shelf, optional exciter (new harmonics above 6 kHz) and band cut, on the listed stems only (out = mix + change). Prints the octave change |

## Game files

| Tool | What it does |
|---|---|
| `$PY -I tools/loop_find.py <file> [bpm] [top_n]` | Music start, fade-out start, candidate loop ends |
| `$PY -I tools/make_loop.py <in> <out_f32.wav> <start> <end> [pre] [fade]` | Cut a seamless whole-file loop (`@t` = exact time, no snap) |
| `$PY -I tools/game_master.py <in_f32.wav> <out_dir> <name> [lufs] [dbtp] [ogg_q]` | Gain to −16 LUFS, limiter only if needed, 24-bit WAV + OGG, checks (incl. lag 0 against the input). Prints `result: PASS` or `FAIL` |
| `$PY -I tools/loop_check.py <loop file> <preview.wav> [s]` | Click check at the wrap (`OK` / `CLICK RISK`) and a listening preview of the wrap |

## Sound effects

| Tool | What it does |
|---|---|
| `$PY -I tools/radio_fx.py <clean voice> <out_dir> clear\|damaged [lufs]` | Military radio effect: band, honk, compressor, grit, hiss, squelch; `damaged` adds crunch, crackle, seeded dropouts. −16 LUFS, Opus. See `radio-voice.md` |
| `$PY -I tools/radio_stoi.py <clean.wav> <radio.ogg> ...` | Intelligibility (STOI) of radio lines against the clean voice, with controls. Needs `pystoi` |
| `$PY -I tools/lock_sfx.py <out_dir> <base_hz> [name] [total_s] [noclick] [--lock=S] [--texture=chord] [--beep-wav= --beep-at= --beep-len=]` | Target-lock sound made in code. See `lock-sfx.md` |

## Known issues

- `game_master.py` cannot level a one-shot shorter than 0.4 s (the LUFS gate). Level a longer file, then cut the short part from it.
- `game_master.py` refuses to overwrite: back up and remove old outputs first.
- `game_master.py` is a gain plus a light safety limiter. On a file with strong peaks the limiter lowers the loudness
  and the script prints `FAIL: loudness`. The file then needs compression before it can reach the target; the script
  does not hide the miss.
- A piped WAV (`ffmpeg ... -f wav - | sox -t wav -`) has no length. A sox effect timed from the end (`fade ... -0`) then
  pads silence (one run wrote a 4 GB file). Use a real file for that. sox prints `Premature EOF` on a piped WAV: harmless.
- `onset_scan.py` also lists piano and drum hits. Check each spot with a spectrogram:
  `sox <file> -n remix 1,2 trim <start> 1.5 highpass 200 spectrogram -o spot.png`.
- Audacity MCP (optional): needs Audacity 3 with mod-script-pipe enabled; close Audacity 4. Its export writes AIFF
  even with a `.wav` name and refuses to overwrite: use a new name for each test. Fixes made with these scripts exist
  only in the WAV, not in the Audacity project.
- Do not use MP3 in a game for loops: MP3 adds silence at the start, which breaks a loop.
