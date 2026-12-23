import os
os.environ.setdefault("FOR_DISABLE_CONSOLE_CTRL_HANDLER", "1")
import sys
import site
import glob
import subprocess
import tempfile


def _setup_cuda_dlls():
    if os.name != "nt":
        return
    roots = set(site.getsitepackages() + [site.getusersitepackages()])
    dirs = []
    for root in roots:
        dirs.extend(glob.glob(os.path.join(root, "nvidia", "*", "bin")))
    for d in dirs:
        try:
            os.add_dll_directory(d)
        except OSError:
            pass
    if dirs:
        os.environ["PATH"] = os.pathsep.join(dirs) + os.pathsep + os.environ.get("PATH", "")


_setup_cuda_dlls()
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

from _deps import ensure  # noqa: E402
ensure(["numpy", "faster_whisper"], "语音转写")

import numpy as np  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402


def decode(path):
    raw = tempfile.mktemp(suffix=".raw")
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", path, "-f", "s16le",
             "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", "-y", raw],
            check=True,
        )
        return np.fromfile(raw, dtype=np.int16).astype(np.float32) / 32768.0
    finally:
        if os.path.exists(raw):
            os.remove(raw)


def fmt(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def main():
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(path)[0] + ".txt"

    device = os.environ.get("FW_DEVICE", "cuda")
    ctype = os.environ.get("FW_COMPUTE", "float16")
    model_name = os.environ.get("FW_MODEL", "large-v3")

    audio = decode(path)
    total = len(audio) / 16000
    print(f"[transcribe] 模型 {model_name}（{device}/{ctype}），首次使用会自动下载并缓存，无需手动", flush=True)

    try:
        model = WhisperModel(model_name, device=device, compute_type=ctype)
    except Exception as e:
        print(f"[warn] {device}/{ctype} unavailable ({e}); falling back to cpu/int8", flush=True)
        model = WhisperModel(model_name, device="cpu", compute_type="int8")

    segments, info = model.transcribe(
        audio,
        language="zh",
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        beam_size=5,
        initial_prompt="以下是普通话的课堂讲授，包含学术术语。",
        condition_on_previous_text=False,
    )

    with open(out, "w", encoding="utf-8") as f:
        for seg in segments:
            line = f"[{fmt(seg.start)} --> {fmt(seg.end)}] {seg.text.strip()}"
            f.write(line + "\n")
            f.flush()
            pct = seg.end / total * 100 if total else 0
            print(f"{pct:5.1f}% {line}", flush=True)


if __name__ == "__main__":
    main()
