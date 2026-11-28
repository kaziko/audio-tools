# Radio voice effect

Turns a clean voice line (any recording or TTS, for example ElevenLabs) into a military radio transmission, in code.
The same input always gives the same output, so a whole set of lines sounds consistent. (TTS "radio" voices tend to be
a lottery: extra sounds, or a failed take.)

`$PY -I tools/radio_fx.py <clean voice file> <out_dir> clear|damaged [lufs=-16]`

| Style | Sound |
|---|---|
| `clear` | A good link: band 300–3000 Hz with a "honk" at 1.8 kHz, a fast compressor, light grit, soft hiss while the key is down, a squelch click at the start and a "kssh" tail at the end |
| `damaged` | A far, bad link: band 400–2600 Hz, more grit, 8 kHz digital crunch (8-bit mu-law), louder hiss, crackle, and short dropouts. The dropouts come from a seed made from the file name, so a rebuild gives the same file |

Output: `<out_dir>/<name>-<style>.wav` (float, 48 kHz mono) and `.ogg` (Opus 64 kb/s), −16 LUFS, true peak at or below
−1 dBTP. It prints one JSON line of checks: length, LUFS, true peak, limiter cuts, power outside 250–3500 Hz, voice start,
dropout times.

Input tips: a dry, clean line works best (no reverb, no music). Leading and trailing silence is trimmed.

## Is it still easy to understand?

`$PY -I tools/radio_stoi.py <clean.wav> <radio.ogg> [more radio files ...]` (needs `pystoi`, see `requirements-stoi.txt`).

STOI is a score from 0 to 1: higher = easier to understand. It prints two controls first: the clean voice against itself
(must be 1.000) and against a shuffled copy (must be low). Compare `clear` and `damaged` of the same line; if `damaged`
gets much lower than the other lines, make that line clearer, or use `clear` for it.

## Listening file

Ask the agent for one file per line: the original (leveled to −16 LUFS), 1 s of silence, `clear`, 1 s, `damaged`.
