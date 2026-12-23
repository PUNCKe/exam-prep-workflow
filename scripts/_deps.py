# -*- coding: utf-8 -*-
"""按需自动安装缺失的 Python 依赖。

脚本在导入第三方模块前调用 ensure([...])：已安装直接返回，缺失时自动执行
pip install，装完再继续。不想要自动安装时设环境变量 EXAM_PREP_NO_AUTO_INSTALL=1。
"""

import importlib
import importlib.util
import os
import subprocess
import sys

SPECS = {
    "requests": "requests>=2.31",
    "playwright": "playwright>=1.40",
    "faster_whisper": "faster-whisper>=1.0",
    "numpy": "numpy>=1.24",
    "pptx": "python-pptx>=1.0",
    "fitz": "PyMuPDF>=1.24",
}


def missing(mods):
    return [m for m in mods if importlib.util.find_spec(m) is None]


def ensure(mods, purpose=""):
    miss = missing(mods)
    if not miss:
        return
    specs = [SPECS.get(m, m) for m in miss]
    hint = f"（{purpose}）" if purpose else ""
    if os.environ.get("EXAM_PREP_NO_AUTO_INSTALL"):
        raise SystemExit(
            f"[deps] 缺少 {', '.join(miss)}{hint}。已禁用自动安装，请手动运行：\n"
            f"  pip install {' '.join(specs)}")
    print(f"[deps] 缺少 {', '.join(miss)}{hint}，首次运行自动安装：", flush=True)
    print("[deps] pip install " + " ".join(specs), flush=True)
    base = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"]
    r = subprocess.run(base + specs)
    if r.returncode != 0:
        print("[deps] 默认安装失败，尝试 --user 重试……", flush=True)
        r = subprocess.run(base + ["--user"] + specs)
    if r.returncode != 0:
        raise SystemExit(
            "[deps] 自动安装失败。可能是系统 Python 受限（如 PEP 668）或网络问题。\n"
            f"请手动运行：\n  pip install {' '.join(specs)}\n"
            "或先建虚拟环境再安装：python -m venv .venv")
    importlib.invalidate_caches()
    still = missing(mods)
    if still:
        raise SystemExit(
            f"[deps] 安装后仍找不到 {', '.join(still)}。请重开终端后重试，或手动 pip install。")
    print("[deps] 安装完成，继续执行。", flush=True)


def install_chromium():
    """Playwright 没有可用浏览器时下载 Chromium。Windows 有 Edge 时不会走到这里。"""
    print("[deps] 未找到可用浏览器，自动下载 Playwright Chromium（约 150 MB，仅一次）……", flush=True)
    r = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"])
    if r.returncode != 0:
        raise SystemExit("[deps] Chromium 下载失败，请手动运行：python -m playwright install chromium")
