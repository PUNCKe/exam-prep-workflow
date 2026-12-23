# -*- coding: utf-8 -*-
"""下载西交 LMS 课程资料（material 类活动里的 PPT/PDF 附件）到 05_课件/教师资料/。

用法（在课程根目录）：
    python scripts/lms_courseware.py --course-id <ID>

需要先用 scripts/lms_login.py 登录。脚本会：
1. 用登录态请求 /api/courses/<id>/activities，保存 _lms/course_activities.json
2. 逐个打开 material 活动页，点击页面上的“下载”按钮，浏览器下载事件直接落盘
3. 对仍缺失的附件，走 pdf.js 查看器捕获签名地址再下载（只读课件常用这一路）

两种方式都失败时会记录日志，不会中断其他资料。
"""

import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from _deps import ensure
ensure(["playwright"], "下载 LMS 课程资料")
from playwright.sync_api import sync_playwright  # noqa: E402
from _lms_common import BASE, course_id_from_config, launch_ctx  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def safe(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().rstrip(".") or "unnamed"


def fetch_course_activities(ctx, cid):
    items = []
    for page in range(1, 50):
        r = ctx.request.get(
            f"{BASE}/api/courses/{cid}/activities?page={page}&page_size=100",
            timeout=60000)
        try:
            data = r.json()
        except Exception:
            break
        if isinstance(data, list):
            batch = data
        elif isinstance(data, dict):
            batch = data.get("items") or (data.get("data") or {}).get("items") or []
        else:
            batch = []
        items.extend(batch)
        if len(batch) < 100:
            break
    return items


def main():
    ap = argparse.ArgumentParser(description="下载西交 LMS 课程资料（教师课件）")
    ap.add_argument("--course-id", default="")
    ap.add_argument("--profile", default=str(ROOT / "_lms" / "edge_profile"))
    ap.add_argument("--out", default=str(ROOT / "05_课件" / "教师资料"))
    ap.add_argument("--method", choices=["auto", "click", "viewer"], default="auto",
                    help="auto 先点“下载”，再走 pdf 查看器；也可只选一种")
    args = ap.parse_args()

    cid = args.course_id or course_id_from_config()
    if not cid:
        raise SystemExit("缺少 --course-id，或在 course_config.json 里填 lms_course_id")
    lms = ROOT / "_lms"
    lms.mkdir(parents=True, exist_ok=True)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    profile = Path(args.profile).expanduser().resolve()
    if not profile.exists():
        raise SystemExit(f"登录态不存在：{profile}\n先运行 python scripts/lms_login.py")
    log_path = lms / "courseware_download.log"

    def log(msg):
        line = f"{time.strftime('%m-%d %H:%M:%S')} {msg}"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line, flush=True)

    saved = []

    with sync_playwright() as p:
        ctx = launch_ctx(p, profile, headless=True, accept_downloads=True)
        acts = fetch_course_activities(ctx, cid)
        if acts:
            (lms / "course_activities.json").write_text(
                json.dumps(acts, ensure_ascii=False, indent=2), encoding="utf-8")
        mats = [a for a in acts if a.get("type") == "material"]
        log(f"activities {len(acts)}, materials {len(mats)}")
        if not mats:
            log("没有 material 类活动；可能课件放在别的活动类型里，先看 _lms/course_activities.json")
            ctx.close()
            return

        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        def on_dl(dl):
            name = safe(dl.suggested_filename)
            target = out / name
            if target.exists() and target.stat().st_size > 0:
                log(f"existing {name}")
            else:
                try:
                    dl.save_as(target)
                    log(f"saved {name} {target.stat().st_size}")
                    saved.append(name)
                except Exception as e:
                    log(f"save_err {name} {e!r}")

        page.on("download", on_dl)

        def open_activity(aid):
            try:
                page.goto(f"{BASE}/course/{cid}/learning-activity#/{aid}",
                          wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(6000)
            except Exception as e:
                log(f"goto_err {aid} {e!r}")
                return False
            return True

        if args.method in ("auto", "click"):
            for m in mats:
                aid = m["id"]
                if not open_activity(aid):
                    continue
                log(f"activity {aid} {m.get('title')}")
                for _ in range(6):
                    clicked = 0
                    loc = page.get_by_text("下载", exact=True)
                    for i in range(loc.count()):
                        try:
                            el = loc.nth(i)
                            if not el.is_visible():
                                continue
                            el.click(timeout=4000)
                            clicked += 1
                            page.wait_for_timeout(2500)
                        except Exception:
                            continue
                    if clicked == 0:
                        break

        if args.method in ("auto", "viewer"):
            for m in mats:
                aid = m["id"]
                for u in m.get("uploads") or []:
                    full = u.get("name") or ""
                    if not full:
                        continue
                    target = out / safe(full)
                    if target.exists() and target.stat().st_size > 0:
                        log(f"skip {full}")
                        continue
                    if not open_activity(aid):
                        continue
                    stem = re.sub(r"\.pdf$", "", full, flags=re.I)
                    try:
                        page.get_by_text(stem).first.click(timeout=8000)
                        log(f"click {stem}")
                    except Exception as e:
                        log(f"click_err {stem} {e!r}")
                        continue
                    url = fname = None
                    for _ in range(20):
                        page.wait_for_timeout(1000)
                        for f in page.frames:
                            if "pdf-viewer?file=" in f.url:
                                q = parse_qs(urlparse(f.url).query)
                                url = (q.get("file") or [None])[0]
                                fname = (q.get("name") or [None])[0]
                                break
                        if url:
                            break
                    if not url:
                        log(f"no_url {stem}")
                        continue
                    out_path = out / safe(fname or full)
                    try:
                        r = ctx.request.get(url, timeout=120000)
                        out_path.write_bytes(r.body())
                        log(f"saved {out_path.name} {out_path.stat().st_size} status={r.status}")
                        saved.append(out_path.name)
                    except Exception as e:
                        log(f"fetch_err {stem} {e!r}")
        ctx.close()
    log(f"done saved={saved}")


if __name__ == "__main__":
    main()
