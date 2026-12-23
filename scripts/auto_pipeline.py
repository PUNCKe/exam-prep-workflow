# -*- coding: utf-8 -*-
"""一键自动流水线：解析直链 → 下载 → 边下边转写 → 纠错 → 刷新面板与索引。

用法（在课程根目录）：
    python scripts/auto_pipeline.py --course-id <ID>
    python scripts/auto_pipeline.py --course-id <ID> --loop-min 30   # 常驻，每 30 分钟查一次新课
    python scripts/auto_pipeline.py --skip-prepare                    # 已有 download_urls.json 时复跑

每轮做的事：
1. 若提供了课程 ID（或 course_config.json 里有 lms_course_id），跑 lms_prepare_course.py 刷新直链
2. 生成下载面板与转写面板；--open 时自动用浏览器打开
3. 后台启动 transcribe_status_loop.py 刷新转写面板状态
4. 后台启动 batch_watch.py 边下载边转写；前台跑 lms_download.py
5. 下载结束后等 batch_watch 把剩余 .done 处理完，清理后台进程
6. 刷新面板、运行 make_index.py 更新课程索引

需先运行 scripts/lms_login.py 保存登录态。
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
LMS = ROOT / "_lms"
BATCH = ROOT / "_batch"
LOG = BATCH / "auto_pipeline.log"


def course_name():
    cfg = ROOT / "course_config.json"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8")).get("course") or ROOT.name
        except Exception:
            pass
    return ROOT.name


def config_course_id():
    cfg = ROOT / "course_config.json"
    if cfg.exists():
        try:
            return str(json.loads(cfg.read_text(encoding="utf-8")).get("lms_course_id") or "")
        except Exception:
            pass
    return ""


def log(msg):
    BATCH.mkdir(parents=True, exist_ok=True)
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def py(script):
    return [sys.executable, str(SCRIPTS / script)]


def run(cmd):
    log("run: " + " ".join(Path(c).name if i == 1 else c for i, c in enumerate(cmd)))
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


def spawn(script, *args):
    out = open(BATCH / f"{Path(script).stem}_stdout.log", "a", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, str(SCRIPTS / script), *args],
        cwd=str(ROOT), stdout=out, stderr=subprocess.STDOUT)
    return proc, out


def stop(proc):
    if proc is None:
        return
    if proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def watch_idle():
    """batch_watch 是否已把现有 .done 全部处理完。"""
    st = load_json(BATCH / "watch_status.json", {})
    if not st:
        return False
    raw_dir = ROOT / "01_视频" / "_原始录屏"
    markers_now = len(list(raw_dir.glob("*.done"))) if raw_dir.exists() else 0
    if st.get("done_markers", -1) != markers_now:
        return False
    c = st.get("counts") or {}
    finished = c.get("done", 0) + c.get("failed", 0) + c.get("bad_video", 0) + c.get("video_missing", 0)
    return (
        c.get("pending", 0) == 0
        and c.get("processing", 0) == 0
        and finished >= markers_now
    )


def wait_watch(watcher, name):
    last = 0.0
    while True:
        if watch_idle():
            return True
        if watcher.poll() is not None:
            log(f"{name} 提前退出，补跑一次 --once")
            run(py("batch_watch.py") + ["--once", "--min-age-min", "0"])
            return watch_idle()
        if time.time() - last > 30:
            c = (load_json(BATCH / "watch_status.json", {}).get("counts") or {})
            log(f"等待转写完成：done={c.get('done', 0)} pending={c.get('pending', 0)} "
                f"processing={c.get('processing', 0)}")
            last = time.time()
        time.sleep(5)


def generate_dashboards(open_browser):
    cmd = py("dashboard.py") + ["--status-dir", str(LMS), "--course", course_name()]
    if open_browser:
        cmd.append("--open")
    run(cmd)
    cmd = py("transcribe_dashboard.py") + ["--status-dir", str(BATCH)]
    if open_browser:
        cmd.append("--open")
    run(cmd)


def cycle(args, first):
    log(f"===== 开始一轮：{course_name()} =====")
    cid = args.course_id or config_course_id()

    if not args.skip_prepare:
        if not cid:
            log("缺少课程 ID：加 --course-id，或在 course_config.json 里写 lms_course_id")
            return False
        if not (LMS / "edge_profile").exists():
            log("没有登录态：先运行 python scripts/lms_login.py")
            return False
        rc = run(py("lms_prepare_course.py") + ["--course-id", cid, "--camera", args.camera])
        if rc != 0:
            log(f"lms_prepare_course.py 失败（返回码 {rc}），登录态可能已过期")
            return False

    generate_dashboards(args.open and first)

    status_proc, status_out = spawn("transcribe_status_loop.py", "--interval", "2")
    watcher = watcher_out = None
    ok = True
    try:
        if not args.no_transcribe:
            watcher, watcher_out = spawn(
                "batch_watch.py", "--interval", "10", "--min-age-min", "0.2")
        dl_cmd = py("lms_download.py") + [
            "--threads", str(args.threads), "--chunk-mb", str(args.chunk_mb)]
        if args.retry_bad:
            dl_cmd.append("--retry-bad")
        rc = run(dl_cmd)
        if rc != 0:
            log(f"lms_download.py 返回码 {rc}，继续处理已下载的部分")
            ok = False
        if watcher is not None:
            wait_watch(watcher, "batch_watch")
            stop(watcher)
            if watcher_out:
                watcher_out.close()
            run(py("batch_watch.py") + ["--once", "--min-age-min", "0"])
    finally:
        stop(watcher)
        stop(status_proc)
        if status_out:
            status_out.close()
        if watcher_out:
            watcher_out.close()

    run(py("transcribe_status_loop.py") + ["--once"])
    run(py("make_index.py") + [str(ROOT)])
    log("===== 本轮结束 =====")
    return ok


def main():
    ap = argparse.ArgumentParser(description="西交 LMS 全流程自动流水线")
    ap.add_argument("--course-id", default="", help="LMS 课程 ID，默认读 course_config.json 的 lms_course_id")
    ap.add_argument("--camera", default="encoder", choices=["encoder", "instructor"])
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--chunk-mb", type=int, default=4)
    ap.add_argument("--retry-bad", action="store_true")
    ap.add_argument("--skip-prepare", action="store_true", help="跳过解析直链，使用现有 _lms/download_urls.json")
    ap.add_argument("--no-transcribe", action="store_true", help="只下载不转写")
    ap.add_argument("--open", action="store_true", help="用浏览器打开下载面板与转写面板")
    ap.add_argument("--loop-min", type=float, default=0, help="大于 0 时每 N 分钟重复一轮，监听新课")
    args = ap.parse_args()

    BATCH.mkdir(parents=True, exist_ok=True)
    first = True
    try:
        while True:
            ok = cycle(args, first)
            first = False
            if args.loop_min <= 0:
                sys.exit(0 if ok else 1)
            log(f"下一轮在 {args.loop_min:g} 分钟后")
            time.sleep(args.loop_min * 60)
    except KeyboardInterrupt:
        log("收到中断，退出")
        sys.exit(130)


if __name__ == "__main__":
    main()
