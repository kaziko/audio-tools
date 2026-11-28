# Show where two versions of a file differ (to prove only the intended spots changed).
# usage: python3 -I tools/diff_regions.py <old> <new>
import sys, subprocess, numpy as np

def load(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "2", "-ar", "44100", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)
a, b = load(sys.argv[1]), load(sys.argv[2]); sr = 44100
print("same length:", len(a) == len(b))
n = min(len(a), len(b)); d = np.abs(a[:n] - b[:n]).max(1)
ch = np.where(d > 1e-5)[0]
if not len(ch):
    print("no differences"); sys.exit()
regs, s, p = [], ch[0], ch[0]
for i in ch[1:]:
    if i - p > sr * 0.05: regs.append((s, p)); s = i
    p = i
regs.append((s, p))
print(f"{len(regs)} changed regions:", ", ".join(f"{x/sr:.2f}-{y/sr:.2f}" for x, y in regs))
