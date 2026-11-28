# Game music: from a song to a game-ready track

How to turn a song (for example an AI-generated Suno WAV) into a game track: same loudness for every track, a seamless
whole-file loop (or a one-shot), OGG for the game and a 24-bit WAV master. Every step is a script; Audacity is not needed.

**Loop results vary.** Most songs have a good loop point, but not all. Always listen to the wrap preview, and play the
loop in your game once.

## Targets (same for every track)

| What | Target | Checked by |
|---|---|---|
| Loudness | −16 LUFS integrated, ±0.5 LU | `game_master.py` (fails outside) |
| True peak | −1.0 dBTP or lower, in the WAV **and** in the decoded OGG | `game_master.py` (fails above) |
| Loop | Whole file loops, no click at the wrap | `loop_check.py` (`OK` / `CLICK RISK`) + your ears |
| Length | OGG and WAV have the same sample count as the loop (gapless) | `game_master.py` (fails if not) |
| Sample rate | Keep the source rate (Suno WAV: 48 kHz) | `measure.sh` |
| Files | `<name>.ogg` (Vorbis q6, ~192 kbps) for the game, `<name>_master.wav` (24-bit) as the master | `measure.sh` |

Why −16 LUFS: game music plays under sound effects and voices. Set the music volume in the engine; do not change the
files. Do not use MP3 in the game: MP3 adds silence at the start, which breaks a loop.

Note: on macOS the Homebrew ffmpeg has no libvorbis encoder, so `game_master.py` uses `oggenc` (vorbis-tools).

## Folder layout

```text
<song>.wav                         source (never changed)
work/<name>/loop_f32.wav           the cut loop, 32-bit float (work file)
work/<name>/<name>_master.wav      24-bit master
work/<name>/<name>.ogg             file for the game
work/<name>/run.log                output of every step
work/previews/<name>_loop-wrap.wav listening check: end of the loop + start of the loop
```

## Steps

Set once: `PY=.venv/bin/python`, `N=<name>`, `SRC=<song>.wav`. Append every step's output to `work/$N/run.log`.

1. **Get the best source, then measure it.** From Suno, download the **WAV**, not the MP3 (in one test the WAV had sound
   up to 20 kHz, the MP3 stopped at 18 kHz; both were the same length and lined up to the sample).
   `bash tools/measure.sh $SRC`: note the loudness, the true peak and the LRA.

2. **Check for problems.** `$PY -I tools/hf_check.py $SRC` and `$PY -I tools/tempo_check.py $SRC`.
   A hard cut-off near 20 kHz (WAV) or 16–18 kHz (MP3) is normal: do not try to fix it. Fix only real problems, and ask
   the user first.

3. **Look at the song shape.** `sox $SRC -n remix 1,2 spectrogram -x 1400 -y 400 -z 80 -o work/$N/shape.png`.
   Find the intro, the loud part and the fade-out. A typical AI song: quiet intro, build, loud part, fade-out.

4. **Find the loop points.** `$PY -I tools/loop_find.py $SRC [bpm]`
   - Loop start = the first hit of the music (printed).
   - Loop end = a downbeat (the first beat of a bar) **before** the fade-out starts. Choose the **last full bar**
     before the fade, so the player hears almost the whole song. The similarity list helps only if the song repeats
     a section; a jump from the loud end back to the quiet intro is fine when it lands on a downbeat.
   - Check the end hit. In a dense mix the hit is easiest to see in the >3 kHz band (a crash). Example around 61.02 s:
     ```bash
     ffmpeg -v error -i $SRC -c:a pcm_f32le hp_in.wav && sox hp_in.wav hp.wav highpass 3000 highpass 3000
     for i in $(seq 0 14); do t=$(echo "61.020 + $i*0.002" | bc); printf "%7.3f " $t; sox hp.wav -n trim $t 0.002 stats 2>&1 | awk '/RMS lev/{print $4}'; done
     ```
     The hit is where the level jumps by 5 dB or more. Check that earlier bars have their hits one bar apart, so you
     know you have a downbeat.
   - In a song where `loop_find.py` finds no good end, a bar grid from the kicks of a drums stem (`docs/stems.md`)
     can find the hits.

5. **Cut the loop.** `$PY -I tools/make_loop.py $SRC work/$N/loop_f32.wav <start> <end>`
   - A plain time is snapped to the nearest strong hit (±60 ms). Write `@61.039` to use a time exactly. Use `@` for the
     end when the snap reports a hit that is not the one from step 4.
   - The script cuts 3 ms before each hit, fades the last 50 ms of the old bar, and adds the 0.4 s before the first hit
     (a swell, a pickup) on top of the loop end.
   - Only the last 0.4 s of the loop may differ from the source: check it.

6. **Level and export.** `$PY -I tools/game_master.py work/$N/loop_f32.wav work/$N $N`
   - One plain gain to −16 LUFS. A limiter (at 4× sample rate) runs only when the true peak would be above −1.3 dBTP.
     The script prints `limiter used: yes/no`.
   - It must print `result: PASS`.

7. **Check the loop wrap.** `$PY -I tools/loop_check.py work/$N/$N.ogg work/previews/${N}_loop-wrap.wav`
   - Must print `OK`. (On a test loop cut with no fade it printed `CLICK RISK`, so the check can find a click.)
   - **Listen** to the preview. The wrap is at 8.0 s. Listen for a click, a missing beat, an extra beat or a wrong chord.

8. **Keep a track log** (a table: source, loop times, gain, loudness, true peak, limiter, wrap result), with numbers
   copied from `run.log`.

## One-shot tracks (no loop)

For music that plays once (an end screen): skip steps 4, 5 and 7. Add an end fade on a real file (not a pipe), e.g.
`sox in_f32.wav out_f32.wav fade t 0 -0 2` for a 2 s fade, then run step 6 on it.

## In the game engine

- Turn on looping for the music file. Check by ear that the engine loops with no gap.
- If the engine re-encodes audio on import, give it `<name>_master.wav` instead of the OGG.
- For a web game, `<audio loop>` can leave a short gap. Decode the file and loop the buffer
  (Web Audio `AudioBufferSourceNode.loop = true`).
