# -*- coding: utf-8 -*-
"""西交 LMS 脚本共用的浏览器启动逻辑与配置读取。"""

import json
from pathlib import Path

from _deps import install_chromium

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://lms.xjtu.edu.cn"


def course_id_from_config():
    cfg = ROOT / "course_config.json"
    if cfg.exists():
        try:
            return str(json.loads(cfg.read_text(encoding="utf-8")).get("lms_course_id") or "")
        except Exception:
            pass
    return ""


def course_name_from_config():
    cfg = ROOT / "course_config.json"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8")).get("course") or ROOT.name
        except Exception:
            pass
    return ROOT.name


def launch_ctx(p, profile, headless=True, **kwargs):
    """优先用系统 Edge（channel=msedge），没有就退回 Playwright Chromium，仍没有就自动下载。"""
    extra = dict(kwargs)
    if headless:
        extra.setdefault("viewport", {"width": 1280, "height": 800})
    else:
        extra.setdefault("no_viewport", True)
    try:
        return p.chromium.launch_persistent_context(
            str(profile), channel="msedge", headless=headless, **extra)
    except Exception:
        pass
    try:
        return p.chromium.launch_persistent_context(str(profile), headless=headless, **extra)
    except Exception:
        install_chromium()
        return p.chromium.launch_persistent_context(str(profile), headless=headless, **extra)
