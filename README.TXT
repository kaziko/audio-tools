AUDIO TOOLS FOR GAME DEVS
=========================

Small command-line tools to make game audio with an AI coding agent:

  * remaster a song (for streaming, or for a game)
  * split a song into stems (drums, bass, other, vocals) and fix the mix
  * make a seamless loop of a music track for a game
  * turn a clean voice line into a military radio voice (clear or damaged)
  * make a target-lock ("lock-on") sound effect in code. You can ask the
    agent to make other sound effects in code the same way, or to rebuild
    a sound you like from its measured pattern (pitch, timing, length;
    never copy its audio). Experiment with your agent.
  * measure loudness, peaks, tempo and high-end problems

You do not need to know audio engineering. You talk to the agent. The agent
runs the tools, reads the numbers and makes listening files for you. You
listen and choose.

The agent cannot hear. Your ears make the final decision. Always.


DISCLAIMER
----------

* These tools and the example prompts were tested with Anthropic models
  (Claude, in Claude Code). Other models can give different results. They
  can skip checks, read numbers wrongly or pick worse options.
* Loops: the loop tools find good loop points in most songs, but results
  vary from song to song. Some songs have no clean loop point. Always
  listen to the loop wrap before you use the file in your game.
* AI-generated music (Suno and similar) was the main test material. Other
  music works, but was tested less.
* No warranty. Keep a copy of your source files. The tools never change
  their input files, but your agent can make mistakes.


WHAT IS IN THIS REPO
--------------------

  README.TXT          this file
  AGENTS.md           rules for the agent (Claude Code reads it via CLAUDE.md)
  docs/tools.md       every tool: what it does, how to call it, known issues
  docs/game-music.md  game music: loudness, loops, OGG export, step by step
  docs/remaster.md    remaster a song for streaming (Spotify targets)
  docs/stems.md       stems, drum punch, mono bass, brighten a dark mix
  docs/radio-voice.md radio voice effect and its intelligibility check
  docs/lock-sfx.md    target-lock sound made in code
  tools/              the scripts
  tools/selftest.sh   makes its own test audio and runs the main tools

There is no audio in this repo. Put your own files where you like (a
folder "work/" in the repo is ignored by git).


INSTALL
-------

You need: Python 3.10 or newer, ffmpeg (with libopus), sox, oggenc.

macOS (Homebrew):
    brew install ffmpeg sox vorbis-tools

Linux (Debian/Ubuntu):
    sudo apt install ffmpeg sox vorbis-tools python3-venv

Windows: use WSL (Ubuntu) and follow the Linux steps.

Python packages, in a venv in the repo folder:
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt

Optional, for stem extraction (big download, a few GB). Use Python 3.10:
    python3.10 -m venv .venv-stems
    .venv-stems/bin/pip install -r requirements-stems.txt

Optional, for the radio intelligibility score:
    .venv/bin/pip install -r requirements-stoi.txt

Check that it all works:
    bash tools/selftest.sh
It must print "passed N/N" (the same number twice).

Optional: Audacity control through MCP. Most work needs no Audacity at
all. If you want the agent to drive Audacity 3, install Audacity MCP
(https://github.com/xDarkzx/Audacity-MCP) and copy .mcp.json.example to
.mcp.json with your own path in it.


HOW TO TALK TO THE AGENT
------------------------

Start your agent (for example `claude`) in this repo folder. Then write
what you want in plain words. Good prompts have four parts:

  1. the file (full path) and what it is
  2. what you want at the end (game loop, streaming master, radio line...)
  3. "read AGENTS.md and docs/<the doc> first"
  4. "ask me before you change anything, and send me preview files"

Copy, change the paths, and paste.

--- Example 1: a looping game music track ---------------------------------

  Make /path/to/battle-theme.wav a looping game music track. It is an
  AI-generated song (Suno WAV). Read AGENTS.md and docs/game-music.md
  first. Targets: -16 LUFS, true peak -1 dBTP, seamless whole-file loop,
  OGG for the game plus a 24-bit WAV master. Track name: battle.
  Show me the song shape and the loop you chose, and why. Give me the
  path of the loop-wrap preview to listen to. Write every step's output
  to work/battle/run.log.

Then listen to the preview. If the wrap sounds wrong, say so:

  The loop wrap has a missing beat. Give me two other loop end options
  and a preview of each.

--- Example 2: one-shot game track (no loop) ------------------------------

  Make /path/to/victory.wav a one-shot game track (it plays once, at the
  end screen). Read AGENTS.md and docs/game-music.md. Same targets as a
  loop: -16 LUFS, -1 dBTP, OGG + 24-bit WAV. Add a 2 s fade at the end.

--- Example 3: full remaster with stems -----------------------------------

  Remaster /path/to/song.wav. Read AGENTS.md, docs/remaster.md and
  docs/stems.md first. Split it into stems. Check the mix: is it dark,
  is the bass wide, are the drums weak? Tell me what you found, with
  numbers. Propose fixes, and make an A/B preview for each fix before you
  apply it. I choose by ear.

Follow-up examples:

  The drums are too soft. Try drum punch on the drums stem only, two
  strengths, and give me an A/B preview.

  The song is too dark. Make a "mild" and a "strong" brighten version of
  the other + drums stems and give me one preview with both.

--- Example 4: radio voice from any voice sample --------------------------

  Make a military radio version of /path/to/line-01.wav. Read AGENTS.md
  and docs/radio-voice.md. Build both styles, clear and damaged. Give me
  one listening file: original, then clear, then damaged. Also check
  intelligibility (STOI) of both.

For many lines:

  Do the same for every .wav file in /path/to/voice-lines/. Put the
  outputs in work/radio/. Give me a table: file, style, LUFS, STOI.

--- Example 5: target-lock sound effect -----------------------------------

  Make a target-lock sound for my game. Read docs/lock-sfx.md. Total
  length 6 s, a 1.5 s steady lock tone at the end, chord texture, no
  click. Make two pitch options (1480 Hz and 1320 Hz base) and one
  preview with both. Level them with game_master.py.

--- Example 6: check a folder of sound effects ----------------------------

  Measure every file in /path/to/sfx/ with tools/measure.sh. Give me a
  table: file, LUFS, true peak, clipping. Tell me which files are much
  louder or quieter than the rest. Do not change any file.

--- Tips -----------------------------------------------------------------

* Ask for previews. The agent can make an A/B file (version A, a gap,
  version B) for every change. You listen, you choose.
* Ask for numbers from the log, not from memory: "copy the numbers from
  run.log".
* One change at a time. If two things sound wrong, fix one, listen, then
  fix the next.
* Tell the agent what you hear, in your own words ("a click at 1:02",
  "the voice is harsh on the S sounds"). It turns that into a check.
* Never let the agent overwrite your source file. AGENTS.md tells it so,
  but check.


CREDITS
-------

* Demucs (stem separation): https://github.com/facebookresearch/demucs
* Audacity MCP (optional): https://github.com/xDarkzx/Audacity-MCP
* STOI score: https://github.com/mpariente/pystoi
* ffmpeg, sox and vorbis-tools do the file work.

License: MIT (see LICENSE).
