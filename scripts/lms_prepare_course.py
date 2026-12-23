# -*- coding: utf-8 -*-
"""枚举西交 LMS 课程回放，解析直链，写入 _lms/download_urls.json。

用法（在课程根目录）：
    python scripts/lms_prepare_course.py --course-id <ID>
    python scripts/lms_prepare_course.py --course-id <ID> --camera instructor
    python scripts/lms_prepare_course.py --course-id <ID> --download

步骤：
1. 用 _lms/edge_profile 里的登录态请求 /api/courses/<id>/live-activities
2. 逐个请求 /api/activities/<id>，取回放视频（encoder 电脑录屏为主，instructor 教师摄像头备用）
3. 用课程页面的会话把 preview 地址解析成预签名直链，探测大小
4. 写 _lms/activities.json 与 _lms/download_urls.json
5. 加 --download 时后台启动 scripts/lms_download.py
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

from _deps import ensure
ensure(["playwright", "requests"], "西交 LMS 枚举与解析")
import requests  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
from _lms_common import BASE, course_id_from_config, launch_ctx  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def fetch_activities(ctx, cid):
    items = []
    for page in range(1, 50):
        r = ctx.request.get(
            f"{BASE}/api/courses/{cid}/live-activities"
            f"?status=&types[]=lecture_live&page={page}&page_size=100",
            timeout=60000)
        batch = (r.json() or {}).get("items") or []
        items.extend(batch)
        if len(batch) < 100:
            break
    return items


def pick_video(activity, camera):
    for v in activity.get("replay_videos", []):
        if v.get("camera_type") == camera:
            return v
    return None


def main():
    ap = argparse.ArgumentParser(description="枚举西交 LMS 课程回放并解析直链")
    ap.add_argument("--course-id", default="", help="LMS 课程 ID，见课程页地址 /course/<id>/；默认读 course_config.json")
    ap.add_argument("--camera", default="encoder", choices=["encoder", "instructor"],
                    help="encoder 电脑录屏（推荐），instructor 教师摄像头（备用）")
    ap.add_argument("--profile", default=str(ROOT / "_lms" / "edge_profile"))
    ap.add_argument("--download", action="store_true", help="解析完成后后台启动 lms_download.py")
    args = ap.parse_args()

    lms = ROOT / "_lms"
    lms.mkdir(parents=True, exist_ok=True)
    profile = Path(args.profile).expanduser().resolve()
    if not profile.exists():
        raise SystemExit(f"登录态不存在：{profile}\n先运行 python scripts/lms_login.py")
    cid = args.course_id or course_id_from_config()
    if not cid:
        raise SystemExit("缺少 --course-id，或在 course_config.json 里填 lms_course_id")
    log_path = lms / "prepare.log"

    def log(msg):
        line = f"{time.strftime('%m-%d %H:%M:%S')} {msg}"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line, flush=True)

    log(f"=== prepare course {cid} camera={args.camera} ===")

    with sync_playwright() as p:
        ctx = launch_ctx(p, profile, headless=True)
        items = fetch_activities(ctx, cid)
        log(f"activities {len(items)}")
        out = []
        for it in items:
            aid = it["id"]
            rec = {
                "id": aid,
                "title": it.get("title"),
                "start_time": it.get("start_time"),
                "end_time": it.get("end_time"),
                "replay_status": None,
                "replay_videos": [],
            }
            try:
                d = ctx.request.get(f"{BASE}/api/activities/{aid}", timeout=30000).json()
                ext = ((d.get("data") or {}).get("external_live_detail") or {})
                rec["replay_status"] = ext.get("status")
                rec["replay_videos"] = [
                    {"camera_id": v.get("camera_id"), "camera_type": v.get("camera_type"),
                     "mute": v.get("mute"), "url": v.get("url")}
                    for v in (ext.get("replay_videos") or [])
                ]
            except Exception as e:
                rec["error"] = repr(e)
            out.append(rec)
            print(rec["title"], rec["start_time"], rec["replay_status"],
                  len(rec["replay_videos"]), flush=True)
        (lms / "activities.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(f"{BASE}/course/{cid}/live-activities",
                      wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3000)
        except Exception as e:
            log(f"warn: open course page failed: {e!r}")

        def resolve(v):
            try:
                rr = ctx.request.get(v["url"], max_redirects=0, timeout=25000,
                                      headers={"Referer": BASE + "/"})
                if rr.status in (301, 302, 303, 307, 308):
                    loc = rr.headers.get("location")
                    return urljoin(BASE, loc) if loc else None
                if rr.status == 200:
                    return v["url"]
            except Exception:
                pass
            return None

        resolved = []
        for a in out:
            v = pick_video(a, args.camera)
            if not v:
                continue
            loc = resolve(v)
            if not loc:
                try:
                    d = ctx.request.get(f"{BASE}/api/activities/{a['id']}", timeout=30000).json()
                    ext = ((d.get("data") or {}).get("external_live_detail") or {})
                    for nv in ext.get("replay_videos") or []:
                        if nv.get("camera_type") == args.camera:
                            v = {"camera_id": nv["camera_id"], "camera_type": args.camera,
                                 "mute": nv.get("mute"), "url": nv["url"]}
                            break
                    loc = resolve(v)
                except Exception:
                    pass
            size = None
            if loc:
                try:
                    h = requests.get(loc, headers={"Range": "bytes=0-0"},
                                     stream=True, timeout=(10, 30))
                    cr = h.headers.get("content-range", "")
                    if "/" in cr:
                        size = int(cr.split("/")[1])
                    h.close()
                except Exception:
                    pass
            resolved.append({
                "id": a["id"], "title": a["title"],
                "start_time": a["start_time"], "end_time": a["end_time"],
                "camera_id": v["camera_id"] if v else None,
                "camera_type": args.camera,
                "url": loc, "bytes": size,
            })
            log(f"resolve {a['title']} {a['start_time']} "
                f"{'OK' if loc else 'FAIL'} {(size or 0)/1024**2:.0f}MB")
            time.sleep(0.2)

        (lms / "download_urls.json").write_text(
            json.dumps(resolved, ensure_ascii=False, indent=2), encoding="utf-8")
        ok = [x for x in resolved if x["url"]]
        total = sum(x["bytes"] or 0 for x in ok)
        log(f"resolved {len(ok)}/{len(resolved)}, total {total/1024**3:.2f} GB")
        ctx.close()

    if args.download:
        outlog = open(lms / "downloader_stdout.log", "a", encoding="utf-8")
        kwargs = {"cwd": str(ROOT), "stdout": outlog, "stderr": subprocess.STDOUT}
        if hasattr(subprocess, "DETACHED_PROCESS"):
            kwargs["creationflags"] = (
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                | getattr(subprocess, "DETACHED_PROCESS", 0))
        else:
            kwargs["start_new_session"] = True
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "scripts" / "lms_download.py")], **kwargs)
        log(f"downloader launched pid={proc.pid}")


if __name__ == "__main__":
    main()
