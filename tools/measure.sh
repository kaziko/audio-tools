#!/usr/bin/env bash
# Loudness, true peak, clipping and format of an audio file.
# usage: tools/measure.sh <file>
set -euo pipefail
f="$1"
file "$f"
ffprobe -v error -show_entries stream=codec_name,sample_rate,channels,bits_per_sample:format=format_name,duration -of default=nw=1 "$f"
ffmpeg -hide_banner -nostats -i "$f" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):"
# sox picks the reader from the extension; read via ffmpeg so a mislabeled AIFF still works.
# Pipe as 32-bit float: the ffmpeg default (16-bit) rounds a 24-bit file and fakes a "Flat factor".
ffmpeg -v error -i "$f" -c:a pcm_f32le -f wav - | sox -t wav - -n stats 2>&1 | grep -E "Pk lev|RMS lev|Flat factor|Pk count"
