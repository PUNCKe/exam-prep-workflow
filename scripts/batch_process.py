# -*- coding: utf-8 -*-
"""批量处理已下载录屏：提取音轨、转写、纠错。

用法：
    python scripts/batch_process.py _batch/queue.json [--force]

队列文件为 JSON 数组，每项字段：
    stem     输出文件名主干，如 第12讲_2026-12-02_常人方法学_上
    video    视频路径，相对项目根目录或绝对路径
    lecture  讲次，如 12
    date     录制日期
    topic    主题
    segment  上或下，可空

支持断点续跑：已有音轨、转写稿、纠错稿的环节会跳过。
状态写入 _batch/process_status.json，日志写入 _batch/process.log。
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "02_音频"
TRANS_DIR = ROOT / "03_转写"
BATCH_DIR = ROOT / "_batch"
STATUS = BATCH_DIR / "process_status.json"
LOG = BATCH_DIR / "process.log"
PCT_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)%")

PYTHON = sys.executable
ENV = dict(os.environ)
ENV["PYTHONIOENCODING"] = "utf-8"
ENV.setdefault("FW_MODEL", "large-v3")
ENV.setdefault("FOR_DISABLE_CONSOLE_CTRL_HANDLER", "1")


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg):
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    line = f"[{now()}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def write_status(state):
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    state["updated"] = now()
    tmp = STATUS.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STATUS)


def probe(video):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(video)],
        capture_output=True,
    )
    out = (r.stdout or b"").decode("utf-8", "replace").strip()
    try:
        duration = float(out)
    except ValueError:
        duration = 0.0
    r2 = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_name", "-of", "default=nw=1:nk=1", str(video)],
        capture_output=True,
    )
    codec = (r2.stdout or b"").decode("utf-8", "replace").strip()
    return duration, codec


def extract_audio(video, audio, codec, force=False):
    if audio.exists() and not force:
        log(f"[skip] 音轨已存在：{audio.name}")
        return
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    acodec = ["-c:a", "copy"] if codec == "aac" else ["-c:a", "aac", "-b:a", "96k"]
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn", *acodec, str(audio)],
        check=True,
    )
    log(f"[ok] 已提取音轨：{audio.name}（{audio.stat().st_size/1024/1024:.0f} MB）")


def transcribe(audio, txt, job, state, force=False):
    if txt.exists() and not force:
        log(f"[skip] 转写稿已存在：{txt.name}")
        return
    TRANS_DIR.mkdir(parents=True, exist_ok=True)
    part = txt.with_name(txt.name + ".part")
    if part.exists():
        part.unlink()
    log(f"[run] 转写开始：{txt.stem}")
    cmd = [PYTHON, str(ROOT / "scripts" / "transcribe.py"), str(audio), str(part)]
    p = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        env=ENV, cwd=str(ROOT),
        creationflags=(subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0),
    )
    last_write = 0.0
    tail = []
    for raw in iter(p.stdout.readline, b""):
        line = raw.decode("utf-8", "replace").rstrip()
        if line:
            tail.append(line)
            tail = tail[-5:]
        m = PCT_RE.match(line)
        if m:
            pct = float(m.group(1))
            job["percent"] = min(pct, 100.0)
            state["running"] = {
                "stem": job["stem"], "stage": "转写", "percent": round(min(pct, 100.0), 1)
            }
            t = time.time()
            if t - last_write >= 2:
                write_status(state)
                last_write = t
    code = p.wait()
    if code != 0:
        log("[err] 转写失败，末行输出：" + (" | ".join(tail) if tail else "(无)"))
        raise subprocess.CalledProcessError(code, cmd)
    os.replace(part, txt)
    log(f"[ok] 转写完成：{txt.name}")


def clean(txt, force=False):
    clean_path = txt.with_name(txt.stem + "_clean.txt")
    if clean_path.exists() and not force:
        log(f"[skip] 纠错稿已存在：{clean_path.name}")
        return
    log(f"[run] 术语纠错：{txt.name}")
    subprocess.run(
        [PYTHON, str(ROOT / "scripts" / "clean.py"), str(txt)],
        check=True, env=ENV, cwd=str(ROOT),
    )
    log(f"[ok] 纠错完成：{clean_path.name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queue")
    ap.add_argument("--force", action="store_true", help="强制重做已有产物")
    args = ap.parse_args()

    queue_path = Path(args.queue)
    if not queue_path.is_absolute():
        queue_path = ROOT / queue_path
    jobs = json.loads(queue_path.read_text(encoding="utf-8"))

    state = {"running": None, "jobs": []}
    for j in jobs:
        state["jobs"].append({
            "stem": j["stem"], "lecture": j.get("lecture", ""),
            "topic": j.get("topic", ""), "status": "pending",
        })
    write_status(state)

    for idx, j in enumerate(jobs):
        stem = j["stem"]
        entry = state["jobs"][idx]
        video = Path(j["video"])
        if not video.is_absolute():
            video = ROOT / video
        if not video.exists():
            entry["status"] = "video_missing"
            log(f"[err] 视频不存在：{video}")
            write_status(state)
            continue

        duration, codec = probe(video)
        if duration < 120:
            entry["status"] = "bad_video"
            entry["duration_min"] = round(duration / 60, 1)
            log(f"[err] 视频无效或时长过短：{video.name}（{duration:.0f} 秒）")
            write_status(state)
            continue

        entry["status"] = "running"
        entry["duration_min"] = round(duration / 60, 1)
        entry["percent"] = 0.0
        state["running"] = {"stem": stem, "stage": "准备", "percent": 0.0}
        write_status(state)
        log(f"===== 开始 {stem}（{duration/60:.0f} 分钟，音频 {codec or '无'}）=====")

        audio = AUDIO_DIR / f"{stem}.m4a"
        txt = TRANS_DIR / f"{stem}.txt"

        try:
            extract_audio(video, audio, codec, args.force)
            state["running"] = {"stem": stem, "stage": "转写", "percent": 0.0}
            write_status(state)
            transcribe(audio, txt, entry, state, args.force)
            state["running"] = {"stem": stem, "stage": "纠错", "percent": 100.0}
            write_status(state)
            clean(txt, args.force)
        except subprocess.CalledProcessError as e:
            entry["status"] = "failed"
            entry["error"] = f"命令失败，返回码 {e.returncode}"
            log(f"[err] {stem} 处理失败：{e}")
            write_status(state)
            continue

        entry["status"] = "done"
        entry["percent"] = 100.0
        state["running"] = None
        write_status(state)
        log(f"===== 完成 {stem} =====")

    done = sum(1 for x in state["jobs"] if x["status"] == "done")
    log(f"全部结束：{done}/{len(jobs)} 段完成")
    state["running"] = None
    state["finished"] = now()
    write_status(state)


if __name__ == "__main__":
    main()
