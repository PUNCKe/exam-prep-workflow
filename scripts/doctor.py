# -*- coding: utf-8 -*-
"""Check the runtime environment for exam-prep-workflow."""

import importlib.util
import platform
import shutil
import sys

# Core workflow (new_course, make_index, check_citations, make_mindmap, package_course)
# only needs the standard library. The items below enable optional stages.
PY_MODULES = [
    ("requests", "下载视频（ingest.py / fetch.py / lms_download.py）"),
    ("playwright", "西交 LMS 登录、枚举、解析直链（lms_*.py）"),
    ("faster_whisper", "语音转写（transcribe.py）"),
    ("pptx", "提取 PPTX（extract_ppt.py）"),
    ("fitz", "提取 PDF（extract_ppt.py，PyMuPDF）"),
]

BINARIES = [
    ("ffmpeg", "提取音轨与解码"),
    ("ffprobe", "校验媒体时长与编码"),
    ("pandoc", "Markdown 转 DOCX"),
]


def main():
    print(f"Python {platform.python_version()} on {platform.system()} {platform.machine()}")

    if sys.version_info < (3, 10):
        print("[fail] 需要 Python 3.10 或更高版本")
        sys.exit(1)
    print("[ok]   Python 版本满足要求（>= 3.10）")
    print("\n核心流程（建库、索引、引用审计、思维导图、打包）：只用标准库，无需额外依赖")

    missing = []
    print("\n可执行文件（用于素材入库与交付）：")
    for name, purpose in BINARIES:
        found = shutil.which(name)
        if found:
            print(f"[ok]   {name:<8} {found}  （{purpose}）")
        else:
            print(f"[warn] {name:<8} 未找到  （{purpose}）")
            missing.append(name)

    print("\nPython 包（用于素材入库）：")
    for mod, purpose in PY_MODULES:
        if importlib.util.find_spec(mod) is not None:
            print(f"[ok]   {mod:<14} （{purpose}）")
        else:
            print(f"[warn] {mod:<14} 未安装  （{purpose}）")
            missing.append(mod)

    if missing:
        print("\n以上是可选项，缺少时对应的素材入库步骤不可用，其余流程不受影响。")
        print("安装：pip install -r requirements.txt，并按 README 安装 ffmpeg 与 pandoc。")
    else:
        print("\n环境完整，所有阶段均可用。")


if __name__ == "__main__":
    main()
