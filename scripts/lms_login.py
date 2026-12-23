# -*- coding: utf-8 -*-
"""西交 LMS 登录：打开可见浏览器窗口，手动完成统一身份认证，保存登录态。

用法（在课程根目录）：
    python scripts/lms_login.py [--profile _lms/edge_profile] [--timeout 600]

登录态保存在课程目录下的 _lms/edge_profile，后续 lms_probe_courses.py、
lms_prepare_course.py 共用同一个 profile。
Windows 优先使用系统自带 Edge；没有 Edge 时自动改用 Playwright Chromium，
两者都没有时会自动下载 Chromium。
"""

import argparse
import time
from pathlib import Path

from _deps import ensure
ensure(["playwright"], "西交 LMS 登录")
from playwright.sync_api import sync_playwright  # noqa: E402
from _lms_common import BASE, launch_ctx  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description="西交 LMS 登录并保存浏览器登录态")
    ap.add_argument("--profile", default=str(ROOT / "_lms" / "edge_profile"))
    ap.add_argument("--timeout", type=int, default=600, help="等待登录的最长秒数")
    args = ap.parse_args()

    profile = Path(args.profile).expanduser().resolve()
    profile.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        ctx = launch_ctx(p, profile, headless=False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            print("goto err", repr(e), flush=True)
        print("请在打开的浏览器窗口里完成统一身份认证登录（最多等待 %d 秒）。" % args.timeout, flush=True)
        ok = False
        deadline = time.time() + args.timeout
        while time.time() < deadline:
            try:
                urls = [pg.url for pg in ctx.pages]
            except Exception:
                break
            if any("lms.xjtu.edu.cn" in u and "login" not in u for u in urls):
                ok = True
                break
            try:
                page.wait_for_timeout(1500)
            except Exception:
                time.sleep(1.5)
        if ok:
            print("LOGIN OK", flush=True)
            time.sleep(8)
        else:
            print("LOGIN TIMEOUT", flush=True)
        try:
            ctx.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
