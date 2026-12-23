# -*- coding: utf-8 -*-
"""批量下载西交 LMS 录屏：4 MB 分块、4 线程、断点续传、ffprobe 校验、进度面板。

用法（在课程根目录）：
    python scripts/lms_download.py [--limit N] [--threads 4] [--chunk-mb 4] [--retry-bad]

读取 _lms/download_urls.json（由 lms_prepare_course.py 生成），
输出到 01_视频/_原始录屏/YYYY-MM-DD_HHMM_录屏.mp4。

经验参数（针对 review-class.xjtu.edu.cn 预签名 mp4）：
- 服务器约在单个响应 6 MB 处提前掐断，分块应设 4 MB，线程 4 路；
  8 MB 分块会把有效速度拖到 0.2 MB/s，8 路以上并行没有提升。
- 下载完用 ffprobe 校验时长，至少 120 秒才算有效；无效文件写 .bad 标记，
  默认不再重试（--retry-bad 可清除标记重试）。
- 每完成一段写 <stem>.done，供 batch_watch.py 自动提音频、转写、纠错。
- 进度写到 _lms/download_status.json 与 download_status.js，供 dashboard.py 读取。
"""

import argparse
import json
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

from _deps import ensure
ensure(["requests"], "下载 LMS 录屏")
import requests  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LMS = ROOT / "_lms"
OUTDIR = ROOT / "01_视频" / "_原始录屏"
STATE = OUTDIR / "_state"
LOG = LMS / "download.log"
STATUS_JSON = LMS / "download_status.json"
STATUS_JS = LMS / "download_status.js"

THREADS = 4
CHUNK = 4 * 1024 * 1024
RETRIES = 6
RETRY_BAD = False
COURSE = ROOT.name

_queue_lock = threading.Lock()
_file_lock = threading.Lock()
STATUS_STOP = threading.Event()
FILES = []


def course_name():
    cfg = ROOT / "course_config.json"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8")).get("course") or ROOT.name
        except Exception:
            pass
    return ROOT.name


def log(msg):
    LMS.mkdir(parents=True, exist_ok=True)
    line = f"{time.strftime('%m-%d %H:%M:%S')} {msg}"
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def local_name(start_iso):
    dt = datetime.strptime(start_iso, "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=8)
    return dt.strftime("%Y-%m-%d_%H%M")


def probe_total(url):
    r = requests.get(url, headers={"Range": "bytes=0-0"}, stream=True, timeout=(15, 60))
    cr = r.headers.get("content-range", "")
    status = r.status_code
    r.close()
    if status != 206 or "/" not in cr:
        raise RuntimeError(f"bad probe: status={status} range={cr!r}")
    total = int(cr.split("/")[1])
    if total < 1024 * 1024:
        raise RuntimeError(f"implausible size: {total}")
    return total


def validate_media(path, min_seconds=120):
    """确认视频能被 ffprobe 读出有效时长，防止把截断文件标成完成。"""
    if not path.exists():
        return False
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True,
    )
    out = (r.stdout or b"").decode("utf-8", "replace").strip()
    try:
        return float(out) >= min_seconds
    except ValueError:
        return False


def load_state(path):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"done": []}


def save_state(path, st):
    path.write_text(json.dumps(st), encoding="utf-8")


def write_status():
    with _file_lock:
        files = [dict(f) for f in FILES]
    total = sum(f["size"] for f in files if f.get("status") != "failed")
    done = sum(f["done"] for f in files)
    files_done = sum(1 for f in files if f.get("status") == "done")
    files_failed = sum(1 for f in files if f.get("status") == "failed")
    current = next((f["name"] for f in files if f.get("status") == "downloading"), "")
    data = {
        "course": COURSE,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "overall": {
            "files_total": len(files),
            "files_done": files_done,
            "files_failed": files_failed,
            "bytes_total": total,
            "bytes_done": done,
            "percent": (done / total * 100) if total else 0,
            "speed_bps": 0,
            "eta_seconds": 0,
        },
        "current": current,
        "files": files,
    }
    return data


def status_loop():
    last_done = 0
    last_t = time.time()
    ema = 0.0
    while not STATUS_STOP.is_set():
        time.sleep(1.5)
        data = write_status()
        now = time.time()
        done = data["overall"]["bytes_done"]
        dt = max(now - last_t, 0.1)
        inst = max(0.0, (done - last_done) / dt)
        ema = inst if ema == 0 else (0.25 * inst + 0.75 * ema)
        data["overall"]["speed_bps"] = ema
        remain = data["overall"]["bytes_total"] - done
        data["overall"]["eta_seconds"] = (remain / ema) if ema > 0 else 0
        for f in data["files"]:
            f["speed_bps"] = ema if f.get("status") == "downloading" else 0
            f["percent"] = (f["done"] / f["size"] * 100) if f.get("size") else 0
        js = "window.DOWNLOAD_STATUS = " + json.dumps(data, ensure_ascii=False) + ";"
        tmp = STATUS_JS.with_suffix(".tmp")
        tmp.write_text(js, encoding="utf-8")
        os.replace(tmp, STATUS_JS)
        tmp = STATUS_JSON.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, STATUS_JSON)
        last_done, last_t = done, now


def prepare_files(entries):
    global FILES
    FILES = []
    for e in entries:
        stem = local_name(e["start_time"])
        f = {
            "name": f"{stem}_录屏.mp4",
            "stem": stem,
            "start_time": e["start_time"],
            "url": e.get("url"),
            "size": 0,
            "done": 0,
            "status": "pending",
            "chunks_done": 0,
            "chunks_total": 0,
            "speed_bps": 0,
        }
        FILES.append(f)

    def probe(f):
        if not f.get("url"):
            f["status"] = "failed"
            return
        bad_mark = OUTDIR / f"{f['stem']}_录屏.bad"
        if bad_mark.exists() and not RETRY_BAD:
            f["status"] = "failed"
            f["error"] = "bad marker"
            return
        try:
            total = probe_total(f["url"])
            with _file_lock:
                f["size"] = total
                f["chunks_total"] = (total + CHUNK - 1) // CHUNK
            done_mark = OUTDIR / f"{f['stem']}_录屏.done"
            out = OUTDIR / f"{f['stem']}_录屏.mp4"
            if done_mark.exists():
                if validate_media(out):
                    f["done"] = total
                    f["status"] = "done"
                else:
                    log(f"INVALID {f['name']} existing file, reset for re-download")
                    done_mark.unlink()
                    state_path = STATE / f"{f['stem']}.json"
                    if state_path.exists():
                        state_path.unlink()
        except Exception as ex:
            log(f"FAIL {f['name']} probe: {ex!r}")
            f["status"] = "failed"

    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(probe, FILES))


def download_one(f):
    stem = f["stem"]
    name = f["name"]
    if f["status"] in ("done", "failed"):
        return f["status"]
    url = f.get("url")
    total = f["size"]
    if not total or total < 1024 * 1024:
        try:
            total = probe_total(url)
            with _file_lock:
                f["size"] = total
                f["chunks_total"] = (total + CHUNK - 1) // CHUNK
        except Exception as ex:
            log(f"FAIL {name} size re-probe: {ex!r}")
            with _file_lock:
                f["status"] = "failed"
            return "fail"
    out = OUTDIR / f"{stem}_录屏.mp4"
    done_mark = OUTDIR / f"{stem}_录屏.done"
    if done_mark.exists() and not validate_media(out):
        log(f"INVALID {name} existing file, reset for re-download")
        done_mark.unlink()
    if out.exists() and out.stat().st_size != total:
        out.unlink()
    with open(out, "ab") as fh:
        fh.truncate(total)

    state_path = STATE / f"{stem}.json"
    st = load_state(state_path)
    done = set(st.get("done", []))
    nchunks = f["chunks_total"] or ((total + CHUNK - 1) // CHUNK)
    todo = [i for i in range(nchunks) if i not in done]
    with _file_lock:
        f["status"] = "downloading"
        f["chunks_total"] = nchunks
        f["chunks_done"] = len(done)
        f["done"] = sum(min(CHUNK, total - i * CHUNK) for i in done)
    log(f"START {name} {total/1024/1024:.0f}MB chunks {len(todo)}/{nchunks}")

    if not todo:
        if not validate_media(out):
            log(f"FAIL {name} validation after resume")
            with _file_lock:
                f["status"] = "failed"
            return "fail"
        done_mark.write_text(str(total), encoding="utf-8")
        with _file_lock:
            f["done"] = total
            f["status"] = "done"
        return "done"

    errors = []

    def worker(q):
        while True:
            with _queue_lock:
                if not q:
                    return
                idx = q.pop(0)
            a = idx * CHUNK
            b = min(a + CHUNK - 1, total - 1)
            pos = a
            attempts = 0
            while pos <= b:
                attempt_written = 0
                try:
                    r = requests.get(url, headers={"Range": f"bytes={pos}-{b}"},
                                     stream=True, timeout=(15, 90))
                    if r.status_code not in (200, 206):
                        raise RuntimeError(f"HTTP {r.status_code}")
                    with open(out, "r+b") as fh:
                        fh.seek(pos)
                        for block in r.iter_content(256 * 1024):
                            if not block:
                                continue
                            fh.write(block)
                            pos += len(block)
                            attempt_written += len(block)
                            with _file_lock:
                                f["done"] += len(block)
                    r.close()
                    if pos <= b:
                        raise RuntimeError("short response")
                except Exception as ex:
                    if attempt_written:
                        with _file_lock:
                            f["done"] -= attempt_written
                    attempts += 1
                    if attempts > RETRIES:
                        with _queue_lock:
                            errors.append((idx, repr(ex)))
                        return
                    time.sleep(min(2 ** attempts, 15))
            with _queue_lock:
                done.add(idx)
                st["done"] = sorted(done)
                save_state(state_path, st)
                got = sum(min(CHUNK, total - i * CHUNK) for i in done)
                pct = got / total * 100
                with _file_lock:
                    f["chunks_done"] = len(done)
                log(f"{name} {idx+1}/{nchunks} {pct:5.1f}%")

    q = list(todo)
    ts = [threading.Thread(target=worker, args=(q,)) for _ in range(min(THREADS, len(todo)))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

    if errors:
        log(f"FAIL {name} errors={errors[:3]}")
        with _file_lock:
            f["status"] = "failed"
        return "fail"
    if not validate_media(out):
        log(f"FAIL {name} validation after download, marking bad")
        bad_mark = OUTDIR / f"{stem}_录屏.bad"
        bad_mark.write_text(f"{total} bytes, invalid duration\n", encoding="utf-8")
        with _file_lock:
            f["status"] = "failed"
        return "fail"
    done_mark.write_text(str(total), encoding="utf-8")
    with _file_lock:
        f["done"] = total
        f["status"] = "done"
    log(f"DONE {name} {total/1024/1024:.0f}MB")
    return "done"


def main():
    global RETRY_BAD, THREADS, CHUNK, COURSE
    ap = argparse.ArgumentParser(description="批量下载西交 LMS 录屏")
    ap.add_argument("--limit", type=int, default=0, help="最多下载前 N 个（按时间倒序）")
    ap.add_argument("--threads", type=int, default=4, help="分块下载线程数，默认 4")
    ap.add_argument("--chunk-mb", type=int, default=4, help="分块大小 MB，默认 4")
    ap.add_argument("--retry-bad", action="store_true", help="清除 .bad 标记并重试")
    args = ap.parse_args()
    RETRY_BAD = args.retry_bad
    THREADS = max(1, args.threads)
    CHUNK = max(1, args.chunk_mb) * 1024 * 1024
    COURSE = course_name()

    OUTDIR.mkdir(parents=True, exist_ok=True)
    STATE.mkdir(parents=True, exist_ok=True)
    LMS.mkdir(parents=True, exist_ok=True)
    if RETRY_BAD:
        for p in OUTDIR.glob("*.bad"):
            p.unlink()

    urls_path = LMS / "download_urls.json"
    if not urls_path.exists():
        raise SystemExit(f"缺少 {urls_path}\n先运行 python scripts/lms_prepare_course.py --course-id <课程ID>")
    entries = json.loads(urls_path.read_text(encoding="utf-8"))
    entries = [e for e in entries if e.get("url")]

    entries.sort(key=lambda e: e["start_time"], reverse=True)
    if args.limit:
        entries = entries[:args.limit]

    log(f"=== batch start, {len(entries)} files ===")
    prepare_files(entries)
    th = threading.Thread(target=status_loop, daemon=True)
    th.start()
    counts = {}
    for f in FILES:
        r = download_one(f)
        counts[r] = counts.get(r, 0) + 1
    STATUS_STOP.set()
    time.sleep(1.8)
    log(f"=== batch end {counts} ===")


if __name__ == "__main__":
    main()
