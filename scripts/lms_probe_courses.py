# -*- coding: utf-8 -*-
"""用已保存的 LMS 登录态列出“我的课程”和课程 ID，方便填 --course-id。

用法（在课程根目录）：
    python scripts/lms_probe_courses.py [--profile _lms/edge_profile]

先运行 scripts/lms_login.py 完成登录。课程 ID 也可以在 LMS 课程页地址
https://lms.xjtu.edu.cn/course/<课程ID>/... 里直接看到。
"""

import argparse
import re
from pathlib import Path

from _deps import ensure
ensure(["playwright"], "列出 LMS 课程")
from playwright.sync_api import sync_playwright  # noqa: E402
from _lms_common import BASE, launch_ctx  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=str(ROOT / "_lms" / "edge_profile"))
    args = ap.parse_args()
    profile = Path(args.profile).expanduser().resolve()
    if not profile.exists():
        raise SystemExit(f"登录态不存在：{profile}\n先运行 python scripts/lms_login.py")

    with sync_playwright() as p:
        ctx = launch_ctx(p, profile, headless=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(8000)
        if "login" in page.url.lower() or "统一身份" in page.title():
            print("NEED_LOGIN：登录态已失效，请重新运行 scripts/lms_login.py")
            ctx.close()
            return
        html = page.content()
        ids = sorted(set(re.findall(r"/course/(\d+)", html)), key=int)
        print("course ids:", ids)
        for cid in ids:
            try:
                page.goto(f"{BASE}/course/{cid}", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2000)
                print(cid, "|", page.title())
            except Exception as e:
                print(cid, "| ERR", repr(e))
        ctx.close()


if __name__ == "__main__":
    main()
