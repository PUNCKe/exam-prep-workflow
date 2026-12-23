# -*- coding: utf-8 -*-
"""常驻监听下载目录，下完一段就转写一段。

用法：
    python scripts/batch_watch.py [--interval 60] [--min-age-min 5] [--once]

依赖：
    _batch/name_map.json     原始文件名到输出主干的映射，未命中的日期用“待识别”
    _batch/watch_registry.json  已处理文件登记表，断点续跑靠它

状态写入 _batch/watch_status.json，日志写入 _batch/watch.log。
下载器每完成一段会写同名 .done 标记，本脚本只处理带 .done 且静默超过
min-age-min 分钟的文件，避免碰到正在写入的视频。
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import batch_process as bp  # noqa: E402

RAW = ROOT / "01_视频" / "_原始录屏"
BATCH = ROOT / "_batch"
REGISTRY = BATCH / "watch_registry.json"
NAME_MAP = BATCH / "name_map.json"
STATUS = BATCH / "watch_status.json"
LOG = BATCH / "watch.log"

PROCESSING_STALE = 6 * 3600
FAILED_RETRY = 6 * 3600
HEARTBEAT = 30 * 60


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg):
    BATCH.mkdir(parents=True, exist_ok=True)
    line = f"[{now()}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path, obj):
    BATCH.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def derive_stem(raw, name_map):
    if raw in name_map:
        return name_map[raw]
    parts = raw.split("_")
    date = parts[0] if parts else "未知日期"
    hm = parts[1] if len(parts) > 1 else "未知时间"
    return f"待识别_{date}_{hm}"


def outputs_done(stem):
    txt = ROOT / "03_转写" / f"{stem}.txt"
    clean = ROOT / "03_转写" / f"{stem}_clean.txt"
    return txt.exists() and clean.exists()


def process_one(raw, video, stem, duration, codec):
    audio = ROOT / "02_音频" / f"{stem}.m4a"
    txt = ROOT / "03_转写" / f"{stem}.txt"
    job = {"stem": stem, "percent": 0.0}
    state = {
        "running": {"stem": stem, "stage": "准备", "percent": 0.0},
        "jobs": [{"stem": stem, "lecture": "", "topic": "", "status": "running", "percent": 0.0}],
    }
    bp.write_status(state)

    log(f"[run] {raw} -> {stem}（{duration/60:.0f} 分钟）")
    bp.extract_audio(video, audio, codec)
    state["running"] = {"stem": stem, "stage": "转写", "percent": 0.0}
    bp.write_status(state)
    bp.transcribe(audio, txt, job, state)
    state["running"] = {"stem": stem, "stage": "纠错", "percent": 100.0}
    bp.write_status(state)
    bp.clean(txt)
    state["running"] = None
    state["jobs"][0]["status"] = "done"
    state["jobs"][0]["percent"] = 100.0
    bp.write_status(state)
    log(f"[done] {stem}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=60, help="扫描间隔秒")
    ap.add_argument("--min-age-min", type=float, default=5, help=".done 标记最短静默分钟")
    ap.add_argument("--once", action="store_true", help="只扫一轮就退出")
    ap.add_argument("--dry-run", action="store_true", help="只报告计划，不实际处理")
    args = ap.parse_args()

    name_map = load_json(NAME_MAP, {})
    registry = load_json(REGISTRY, {})
    log(f"监听启动：间隔 {args.interval} 秒，静默期 {args.min_age_min} 分钟，命名表 {len(name_map)} 条")

    last_beat = 0.0
    while True:
        scan_start = time.time()
        done_files = sorted(RAW.glob("*.done"))
        pending = []
        skipped = 0

        for marker in done_files:
            raw = marker.name[:-5]  # 去掉 .done
            video = RAW / f"{raw}.mp4"
            entry = registry.get(raw) or {}

            age = time.time() - marker.stat().st_mtime
            if age < args.min_age_min * 60:
                skipped += 1
                continue
            if not video.exists():
                if entry.get("status") != "video_missing":
                    registry[raw] = {"status": "video_missing", "checked_at": now(),
                                     "checked_ts": time.time()}
                    log(f"[warn] 有 .done 但视频不存在：{raw}")
                continue

            vstat = video.stat()
            if entry.get("status") == "bad_video" and vstat.st_mtime <= entry.get("checked_ts", 0):
                continue
            if entry.get("status") == "done" and outputs_done(entry.get("stem", "")):
                continue
            if entry.get("status") == "processing" and time.time() - entry.get("updated_ts", 0) < PROCESSING_STALE:
                continue
            if entry.get("status") == "failed" and time.time() - entry.get("updated_ts", 0) < FAILED_RETRY:
                continue

            pending.append((marker, raw, video))

        for marker, raw, video in pending:
            stem = derive_stem(raw, name_map)
            if outputs_done(stem):
                registry[raw] = {"stem": stem, "status": "done", "checked_at": now(),
                                 "checked_ts": time.time(), "updated_ts": time.time(),
                                 "duration_min": None, "note": "已有产物，补登记"}
                save_json(REGISTRY, registry)
                log(f"[skip] 已有产物，补登记：{raw} -> {stem}")
                continue

            duration, codec = bp.probe(video)
            if args.dry_run:
                log(f"[plan] {raw} -> {stem}（{duration/60:.0f} 分钟，{codec or '无音频'}）")
                continue
            if duration < 120:
                registry[raw] = {"stem": stem, "status": "bad_video", "checked_at": now(),
                                 "checked_ts": time.time(), "updated_ts": time.time(),
                                 "duration_min": round(duration / 60, 1)}
                save_json(REGISTRY, registry)
                log(f"[bad] 视频无有效时长，跳过：{raw}（{duration:.0f} 秒）")
                continue

            registry[raw] = {"stem": stem, "status": "processing", "checked_at": now(),
                             "checked_ts": time.time(), "updated_ts": time.time(),
                             "duration_min": round(duration / 60, 1)}
            save_json(REGISTRY, registry)

            try:
                process_one(raw, video, stem, duration, codec)
            except Exception as e:
                registry[raw] = {"stem": stem, "status": "failed", "checked_at": now(),
                                 "checked_ts": time.time(), "updated_ts": time.time(),
                                 "duration_min": round(duration / 60, 1), "error": str(e)}
                save_json(REGISTRY, registry)
                log(f"[err] 处理失败：{raw}，{e}")
                continue

            registry[raw] = {"stem": stem, "status": "done", "checked_at": now(),
                             "checked_ts": time.time(), "updated_ts": time.time(),
                             "duration_min": round(duration / 60, 1)}
            save_json(REGISTRY, registry)

        counts = {"done": 0, "bad_video": 0, "failed": 0, "processing": 0,
                  "video_missing": 0, "pending": 0}
        for marker in done_files:
            raw = marker.name[:-5]
            st = (registry.get(raw) or {}).get("status", "pending")
            counts[st] = counts.get(st, 0) + 1
        save_json(STATUS, {"updated": now(), "done_markers": len(done_files),
                           "counts": counts, "interval": args.interval})

        if pending:
            log(f"本轮处理 {len(pending)} 段，完成标记合计 {len(done_files)} 个")
        elif time.time() - last_beat >= HEARTBEAT:
            log(f"空闲心跳：完成标记 {len(done_files)} 个，静默跳过 {skipped} 个")
            last_beat = time.time()

        if args.once:
            break
        time.sleep(max(5, args.interval))


if __name__ == "__main__":
    main()
