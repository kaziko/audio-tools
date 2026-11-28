# Split a song into stems (drums, bass, other, vocals) with Demucs, for drum processing.
# usage: .venv-stems/bin/python -I tools/split_stems.py <in.wav> <out_dir> [model=htdemucs_ft]
# Writes <out_dir>/<stem>.wav (32-bit float, at the source sample rate, same sample count as the source).
# Demucs runs at 44.1 kHz: the input is resampled down (ffmpeg swr, filter_size 128), the stems back up.
# Prints how well the stems add back up to the mix (the residual is kept out of the drum edit anyway:
# tools/punch.py adds only the change to the drums onto the original mix).
import sys, os, subprocess, time, numpy as np, torch
from demucs.pretrained import get_model
from demucs.apply import apply_model

src, out_dir = sys.argv[1], sys.argv[2]
name = sys.argv[3] if len(sys.argv) > 3 else "htdemucs_ft"
os.makedirs(out_dir, exist_ok=True)
sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                         "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip())

def read(f, rate):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-af", f"aresample={rate}:filter_size=128:cutoff=0.97",
                          "-f", "f32le", "-ac", "2", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)

x_src = read(src, sr)
model = get_model(name); model.eval()
x = read(src, model.samplerate)
dev = os.environ.get("DEMUCS_DEVICE", "cpu")   # MPS fails: "Output channels > 65536 not supported" (torch 2.5.1)
t0 = time.time()
wav = torch.from_numpy(x.T.copy())
ref = wav.mean(0); m, s = ref.mean(), ref.std()
with torch.no_grad():
    out = apply_model(model, ((wav - m) / s)[None], device=dev, shifts=1, split=True, overlap=0.25, progress=False)[0]
out = out * s + m
print(f"model {name} on {dev}, {time.time() - t0:.1f} s, stems {model.sources}")

total = np.zeros_like(x_src, dtype=np.float64)
for i, stem in enumerate(model.sources):
    y = out[i].cpu().numpy().T.astype(np.float32)
    f = f"{out_dir}/{stem}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(model.samplerate), "-ac", "2", "-i", "-",
                    "-af", f"aresample={sr}:filter_size=128:cutoff=0.97", "-c:a", "pcm_f32le", f"{out_dir}/.tmp.wav"],
                   input=y.tobytes(), check=True)
    z = read(f"{out_dir}/.tmp.wav", sr)
    z = np.pad(z, ((0, max(0, len(x_src) - len(z))), (0, 0)))[:len(x_src)]   # resampling can be off by a sample
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", f],
                   input=z.tobytes(), check=True)
    total += z
    print(f"{stem:7s} RMS {20*np.log10(np.sqrt(np.mean(z.astype(np.float64)**2)) + 1e-12):6.1f} dBFS, {len(z)} samples -> {f}")
os.remove(f"{out_dir}/.tmp.wav")
res = x_src - total
print(f"mix RMS {20*np.log10(np.sqrt(np.mean(x_src.astype(np.float64)**2))):.1f} dBFS; "
      f"residual (mix - sum of stems) RMS {20*np.log10(np.sqrt(np.mean(res**2)) + 1e-12):.1f} dBFS")
