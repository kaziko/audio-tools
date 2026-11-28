# Remaster a song for streaming

For a song you want to publish (Spotify and similar). For game files use `game-music.md`; for mix fixes with stems
see `stems.md`.

## Targets (Spotify)

- About −14 LUFS integrated, true peak −1.0 dBTP or lower (−2 dBTP if louder than −14 LUFS).
- No clipping (sox "Flat factor" 0 in `measure.sh`). Keep the LRA close to the source.
- Final file: WAV 24-bit (`ffmpeg -i in_f32.wav -c:a pcm_s24le out.wav`). Keep the previous version.

`measure.sh` pipes 32-bit float to sox. With 16-bit, sox showed a false "Flat factor" on 24-bit files.

## Steps

1. Measure the source: `bash tools/measure.sh <file>`.
2. High-end check: `$PY -I tools/hf_check.py <file>`. Remove only real problems, and ask first.
3. Mix check with stems (optional): `docs/stems.md`.
4. Mastering. `game_master.py <in> <out_dir> <name> -14 -1.0` is a gain and a light safety limiter, not a full
   master. It works on a song that is already dense. On a song with strong peaks (hard drum hits) the limiter takes
   loudness away and the script prints `FAIL: loudness` (on a synthetic drum test: −14.7 LUFS for a −14 target). Then
   the song needs real compression or limiting first, for example from a mastering plugin. With a plugin (for example iZotope Ozone in Audacity):
   in Audacity, Ozone as a real-time track effect renders only on export, and the maximizer must be on and last
   (ceiling −1.0, true peak on). Export a test and measure it against the targets.
5. Vocals: check balance and harshness. In quiet parts and spoken words, scan word starts (`onset_scan.py`) for clicks
   and loud syllables. Fix with `soften_spots.py`. Send A/B previews before you change the master.
6. AI signs: tempo (`tempo_check.py`), word-start clicks, high-end artifacts. Tell the user what to check by ear.
7. Final: 24-bit WAV, keep the old version, verify all numbers, and prove only the intended spots changed
   (`diff_regions.py`).

## Example prompt

```text
Help me remaster <song file path> to a Spotify-ready master. It is an AI-generated song.
Read AGENTS.md, docs/remaster.md and docs/tools.md first.

1. Measure the source (measure.sh).
2. High-end check (hf_check.py). Remove only real problems, ask me first.
3. Master to about -14 LUFS, true peak -1 dBTP. Tell me what you did and show the numbers.
4. Vocals: check balance and harshness. Scan word starts in quiet parts (onset_scan.py) for
   clicks and loud syllables. Send A/B preview clips before changing the master.
5. AI signs: tempo (tempo_check.py), word-start clicks, high-end artifacts. Tell me what to check by ear.
6. Final: 24-bit WAV, keep the old version, verify all numbers, and prove only the intended
   spots changed (diff_regions.py).
```
