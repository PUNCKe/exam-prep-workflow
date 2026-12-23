# -*- coding: utf-8 -*-
"""把转写进度写成面板可读的 _batch/transcribe_status.js，默认每 3 秒刷新。

用法（在课程根目录）：
    python scripts/transcribe_status_loop.py            # 常驻，配合转写面板
    python scripts/transcribe_status_loop.py --once     # 只刷新一次

数据来源：
    _lms/download_urls.json      LMS 全部回放活动（可选）
    _batch/name_map.json         原始文件名到讲次名的映射
    _batch/queue.json            手动批量队列（可选）
    _batch/watch_registry.json   batch_watch 登记表
    _batch/process_status.json   batch_process 当前进度
    01_视频/_原始录屏/*.done      已完成下载的标记
    03_转写/*_clean.txt          已完成的最终产物

不启动转写，只读状态，可以和 batch_watch.py / batch_process.py 同时运行。
"""

import argparse
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "01_视频" / "_原始录屏"
BATCH = ROOT / "_batch"
LMS = ROOT / "_lms"
TRANS = ROOT / "03_转写"
OUT_JS = BATCH / "transcribe_status.js"
OUT_JSON = BATCH / "transcribe_status.json"
LOG = BATCH / "transcribe_status.log"


def course_name():
    cfg = ROOT / "course_config.json"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8")).get("course") or ROOT.name
        except Exception:
            pass
    return ROOT.name


def log(msg):
    BATCH.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def local_stem(start_iso):
    dt = datetime.strptime(start_iso, "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=8)
    return dt.strftime("%Y-%m-%d_%H%M")


def current_running():
    st = load_json(BATCH / "process_status.json", {})
    running = st.get("running")
    if not running:
        return None
    try:
        updated = datetime.strptime(st.get("updated", ""), "%Y-%m-%d %H:%M:%S")
        if (datetime.now() - updated).total_seconds() > 120:
            return None
    except Exception:
        return None
    return running


def stem_for(raw, name_map):
    return name_map.get(raw) or ("待识别_" + raw.replace("_录屏", ""))


def collect_entries(name_map):
    entries = []
    seen_raw = set()
    seen_stem = set()

    def add(raw, stem, video):
        if stem in seen_stem:
            return
        seen_stem.add(stem)
        if raw:
            seen_raw.add(raw)
        entries.append({"raw": raw or video.name, "stem": stem, "video": video})

    for e in load_json(LMS / "download_urls.json", []):
        if not e.get("start_time"):
            continue
        raw = local_stem(e["start_time"]) + "_录屏"
        add(raw, stem_for(raw, name_map), RAW / f"{raw}.mp4")

    for j in load_json(BATCH / "queue.json", []):
        video = Path(j.get("video", ""))
        if not video.is_absolute():
            video = ROOT / video
        add(Path(j.get("video", "")).name, j.get("stem") or video.stem, video)

    if RAW.exists():
        for marker in sorted(RAW.glob("*.done")):
            raw = marker.name[:-5]
            if raw in seen_raw:
                continue
            add(raw, stem_for(raw, name_map), RAW / f"{raw}.mp4")

    return entries


def build():
    name_map = load_json(BATCH / "name_map.json", {})
    registry = load_json(BATCH / "watch_registry.json", {})
    running = current_running()
    current_stem = running.get("stem") if running else ""
    entries = collect_entries(name_map)

    files = []
    for e in entries:
        raw, stem, video = e["raw"], e["stem"], e["video"]
        clean = TRANS / f"{stem}_clean.txt"
        reg = registry.get(raw) or {}
        reg_status = reg.get("status", "")
        is_current = bool(current_stem and stem == current_stem)

        if clean.exists():
            status, progress = "done", 100.0
        elif reg_status == "bad_video":
            status, progress = "bad_video", 0.0
        elif reg_status == "failed":
            status, progress = "failed", 0.0
        elif is_current:
            status, progress = "transcribing", float(running.get("percent") or 0)
        elif e["raw"] and ((RAW / f"{e['raw']}.done").exists() or video.exists()):
            status, progress = "pending", 0.0
        else:
            status, progress = "missing", 0.0

        files.append({
            "raw": raw,
            "name": stem,
            "status": status,
            "progress": round(progress, 1),
            "duration_min": reg.get("duration_min"),
            "updated": reg.get("checked_at", ""),
        })

    files.sort(key=lambda x: x["raw"])
    total = len(files)
    def count(s):
        return sum(1 for x in files if x["status"] == s)
    done = count("done")
    data = {
        "course": course_name(),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "overall": {
            "segments_total": total,
            "segments_done": done,
            "segments_pending": count("pending"),
            "segments_bad": count("bad_video"),
            "segments_failed": count("failed"),
            "segments_missing": count("missing"),
            "segments_transcribing": count("transcribing"),
            "percent": round(done / total * 100, 1) if total else 0,
        },
        "current": {
            "stem": current_stem,
            "stage": running.get("stage", "") if running else "",
            "percent": round(float(running.get("percent") or 0), 1) if running else 0,
        } if running else None,
        "files": files,
    }
    return data


def write_once():
    data = build()
    js = "window.TRANSCRIBE_STATUS = " + json.dumps(data, ensure_ascii=False) + ";"
    tmp = OUT_JS.with_suffix(".tmp")
    tmp.write_text(js, encoding="utf-8")
    os.replace(tmp, OUT_JS)
    tmp = OUT_JSON.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, OUT_JSON)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=float, default=3, help="刷新间隔秒")
    ap.add_argument("--once", action="store_true", help="只写一次就退出")
    args = ap.parse_args()
    BATCH.mkdir(parents=True, exist_ok=True)
    if args.once:
        data = write_once()
        print(f"[ok] {OUT_JSON} 段数 {data['overall']['segments_total']}，已完成 {data['overall']['segments_done']}")
        return
    log("转写状态循环启动")
    while True:
        try:
            write_once()
        except Exception as e:
            log(f"刷新失败：{e!r}")
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
