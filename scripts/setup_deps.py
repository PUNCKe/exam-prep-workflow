# -*- coding: utf-8 -*-
"""一次性安装全部 Python 依赖，之后脚本运行不再需要联网装包。

用法（任意目录）：
    python scripts/setup_deps.py

也可以不跑这个脚本，各脚本在缺少模块时会自动按需安装。
系统级工具 ffmpeg / ffprobe / pandoc 不通过 pip 安装，装完会打印检查结果。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _deps import ensure  # noqa: E402


def main():
    ensure(["requests", "playwright", "numpy", "faster_whisper", "pptx", "fitz"], "全部可选阶段")
    print("\n[done] Python 依赖就绪。")
    print("下一步建议：")
    print("  1. python scripts/doctor.py     检查 ffmpeg / ffprobe / pandoc")
    print("  2. python scripts/lms_login.py  登录西交 LMS（用 LMS 脚本时）")
    print("  3. 首次转写会自动下载 faster-whisper 模型（large-v3 约 3 GB），之后复用本地缓存；")
    print("     想更快可以先设环境变量 FW_MODEL=small 或 FW_DEVICE=cpu。")


if __name__ == "__main__":
    main()
