#!/usr/bin/env bash
# Self-test: makes its own test audio (no files of yours are used) and runs the main tools on it.
# usage: bash tools/selftest.sh [python]      default python: .venv/bin/python, else python3
# Prints one line per step with its exit code, then a tally line: "passed N/M".
# The test audio is synthetic: it proves the tools run on this machine, not how good a result sounds.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(dirname "$here")"
PY="${1:-}"
if [ -z "$PY" ]; then
  if [ -x "$root/.venv/bin/python" ]; then PY="$root/.venv/bin/python"; else PY="python3"; fi
fi
for t in ffmpeg ffprobe sox oggenc; do
  command -v "$t" >/dev/null || { echo "MISSING: $t (see README.TXT, Install)"; exit 1; }
done
"$PY" -I -c "import numpy, scipy, soundfile" || { echo "MISSING: numpy/scipy/soundfile for $PY (pip install -r requirements.txt)"; exit 1; }

W="$(mktemp -d "${TMPDIR:-/tmp}/audio-tools-selftest.XXXXXX")"
echo "work folder: $W"
pass=0; total=0
step() {  # step <name> <command...>
  local name="$1"; shift
  total=$((total + 1))
  "$@" >"$W/$name.log" 2>&1
  local rc=$?
  [ $rc -eq 0 ] && pass=$((pass + 1))
  printf '%-14s exit %d  (log: %s)\n' "$name" "$rc" "$W/$name.log"
}

# 1. Test song: 40 s, 48 kHz stereo, 120 BPM kick + hat, a chord pad, a 4 s fade-out.
"$PY" -I - "$W/song.wav" <<'EOF'
import sys, numpy as np, soundfile as sf
sr, dur, bpm = 48000, 40.0, 120.0
t = np.arange(int(sr * dur)) / sr
rng = np.random.default_rng(1)
y = np.zeros((len(t), 2))
pad = sum(np.sin(2 * np.pi * f * t) for f in (220.0, 277.18, 329.63)) * 0.05
y += np.stack([pad, np.roll(pad, 240)], 1)
for b in np.arange(1.0, dur - 1, 60 / bpm):
    i = int(b * sr); n = int(0.25 * sr); k = np.arange(n) / sr
    kick = np.sin(2 * np.pi * (50 + 80 * np.exp(-k / 0.02)) * k) * np.exp(-k / 0.08) * 0.6
    y[i:i + n] += kick[:, None]
    h = int(0.03 * sr); j = i + int(30 / bpm * sr)
    y[j:j + h] += (rng.standard_normal(h) * np.exp(-np.arange(h) / sr / 0.005) * 0.15)[:, None]
f = int(4 * sr); y[-f:] *= np.linspace(1, 0, f)[:, None]
sf.write(sys.argv[1], y.astype(np.float32), sr, subtype="PCM_24")
EOF
echo "test song: $W/song.wav (exit $?)"

# 2. Test voice: macOS `say` if present, else a tone with a speech-like wobble.
if command -v say >/dev/null; then
  say -o "$W/voice.aiff" "Radio check. This is a test. Do you copy?" && ffmpeg -v error -y -i "$W/voice.aiff" "$W/voice.wav"
else
  sox -n -r 48000 -c 1 "$W/voice.wav" synth 3 sine 180 tremolo 5 80 vol 0.5
fi
echo "test voice: $W/voice.wav (exit $?)"

step measure     bash "$here/measure.sh" "$W/song.wav"
step hf_check    "$PY" -I "$here/hf_check.py" "$W/song.wav"
step tempo_check "$PY" -I "$here/tempo_check.py" "$W/song.wav" 4 32
step loop_find   "$PY" -I "$here/loop_find.py" "$W/song.wav" 120
step make_loop   "$PY" -I "$here/make_loop.py" "$W/song.wav" "$W/loop_f32.wav" 1.0 33.0
step game_master "$PY" -I "$here/game_master.py" "$W/loop_f32.wav" "$W/game" loop
step loop_check  "$PY" -I "$here/loop_check.py" "$W/game/loop.ogg" "$W/loop-wrap.wav"
step mono_bass   "$PY" -I "$here/mono_bass.py" "$W/song.wav" "$W/mono_f32.wav"
step punch       "$PY" -I "$here/punch.py" "$W/song.wav" "$W/punch_f32.wav"
step brighten    "$PY" -I "$here/brighten.py" "$W/song.wav" "$W/bright_f32.wav" 3000 3 off
step diff        "$PY" -I "$here/diff_regions.py" "$W/song.wav" "$W/punch_f32.wav"
step radio_clear "$PY" -I "$here/radio_fx.py" "$W/voice.wav" "$W/radio" clear
step radio_dmg   "$PY" -I "$here/radio_fx.py" "$W/voice.wav" "$W/radio" damaged
step gm_PASS     /usr/bin/grep -q "result: PASS" "$W/game_master.log"
step wrap_OK     /usr/bin/grep -q -- "-> OK" "$W/loop_check.log"
step lock_sfx    "$PY" -I "$here/lock_sfx.py" "$W/lock" 1480 lock 8.0 noclick --lock=1.5 --texture=chord

echo "passed $pass/$total"
echo "Listen to: $W/loop-wrap.wav  $W/radio/  $W/lock/"
[ "$pass" -eq "$total" ]
