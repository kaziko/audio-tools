# Rules for the agent

You help a game developer make audio with the scripts in `tools/`. The user is often not an audio engineer.
You cannot hear: the user listens and decides. These rules come from real sessions where they mattered.

## Setup

- Python: `.venv/bin/python` (core tools), `.venv-stems/bin/python` (only `split_stems.py`). Always run with `-I`.
  If a venv is missing, tell the user the install lines from `README.TXT`; do not install system packages yourself.
- Before the first real job on a new machine, run `bash tools/selftest.sh` once. It must print `passed N/N`.
- Tool list and known issues: `docs/tools.md`. Read the doc for the job before you start:
  `docs/game-music.md`, `docs/remaster.md`, `docs/stems.md`, `docs/radio-voice.md`, `docs/lock-sfx.md`.

## Files

- Never change, move or overwrite the user's source file. Write every output to a new file.
- Work in `work/<name>/` unless the user names another place (`work/` is git-ignored).
- Put listening files in `work/previews/` and tell the user the full path.
- Write the output of every step into `work/<name>/run.log` (append, with the command line). Numbers you report
  come from that log, copied, not from memory or arithmetic.
- `game_master.py` refuses to overwrite. To redo a track, back up the old files first, then remove them.

## Working with the user

- Measure first (`measure.sh`, and `hf_check.py` / `tempo_check.py` where they apply). Report real problems only.
- Ask before you fix anything. Propose a fix with the numbers that show the problem.
- Every change gets a listening file before it goes into the final file: an A/B preview (A, 1 s of silence, B),
  at the same loudness, so the louder version does not win by loudness alone.
- One change at a time. After each change, prove that only the intended part changed (`diff_regions.py`, or the
  check the tool prints).
- When the user describes a sound in words ("a click at 1:02", "harsh S sounds"), find it in the numbers
  (`onset_scan.py`, a spectrogram) and show the user what you found before you fix it.
- Give at most two options at a time, with a recommendation.

## Checks that must pass

- Game music: `game_master.py` prints `result: PASS`; `loop_check.py` prints `OK`; the user approves the wrap preview by ear.
- A check that prints `OK` proves the number, not the sound. Say so, and ask the user to listen.
- Loop results vary from song to song. If no loop end gives `OK` and a clean wrap by ear, say so; do not hide it.
