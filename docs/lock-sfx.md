# Target-lock sound, made in code

A lock-on sound in the common film and game pattern: short "seek" beeps that speed up, then a steady "lock" tone, and
optionally a small "click" when the lock is complete. Made from code: no samples, so no copyright problem with the sound
itself. To match a reference sound, measure it (pitch, beep timing, length) and use the numbers; do not copy its audio.

`$PY -I tools/lock_sfx.py <out_dir> <base_hz> [name] [total_s] [noclick] [options]`

Output: `<out_dir>/<name>_full_f32.wav` (and `<name>_click_f32.wav`, the click alone), 48 kHz mono float, peak 0.5.
Level it for the game with `game_master.py` (it needs a file of at least 0.4 s; to get a click file at the same level,
cut it from the leveled full file). Prints one JSON line with the beep times and lengths.

## Layouts

| Call | Result |
|---|---|
| `lock_sfx.py out 1480` | Short layout, 2.539 s: 13 beeps (0.20 s to 0.065 s apart), 0.85 s lock tone, click |
| `lock_sfx.py out 1480 lock 8.0` | Long layout, exactly 8.0 s: beeps from 0.32 s to 0.06 s apart, pitch steps up at 1/3 and 2/3, 2.8 s lock tone, click |
| `lock_sfx.py out 1480 lock 8.0 noclick` | Long layout, no click: the lock tone runs to the end |
| `... noclick --lock=1.5` | Lock tone 1.5 s; the seek beeps fill the rest |

## Options

- `--texture=chord`: each beep is a chord, not one note (a buzzy low voice, the base pulse, a high voice, soft
  saturation). Richer, more like many game lock sounds.
- `--beep-wav=PATH --beep-at=S --beep-len=S`: each tick is one recorded beep, cut from `PATH` at `S` s, `S` s long. The
  lock tone loops the steadiest end of that beep. `base_hz` sets the pitch (the beep is resampled like a tape-speed shift).
  Choose a long, steady beep; check the loop in the listening file.
- `base_hz`: the beep pitch. The lock tone is 2 semitones (short layout) or 3 semitones (long layout) above it.
  Try two pitches (for example 1480 and 1320) and let the user choose by ear.

## Example

```bash
$PY -I tools/lock_sfx.py work/lock/A 1480 lock_A 6.0 noclick --lock=1.5 --texture=chord
$PY -I tools/game_master.py work/lock/A/lock_A_full_f32.wav work/lock/A lock_A
```
