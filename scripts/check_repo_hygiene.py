# -*- coding: utf-8 -*-
"""检查仓库文本文件里是否混入硬编码的本地盘符路径（例如 Windows 用户目录绝对路径）。

用法（仓库根目录）：
    python scripts/check_repo_hygiene.py

CI 会运行这个脚本；本地提交前也可以先跑一遍。
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELF = Path(__file__).resolve()
EXTS = {".py", ".md", ".yml", ".yaml", ".txt", ".json", ".tsv", ".csv", ".html"}
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}
# 盘符路径：单个字母加冒号再加斜杠，前面不能紧挨字母（避免把 http:// 误判）
RX = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]")


def main():
    bad = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path == SELF:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in EXTS:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if RX.search(line):
                bad.append(f"{path.relative_to(ROOT)}:{i}: {line.strip()[:100]}")
    if bad:
        print("发现硬编码的盘符路径，请改成相对路径、./ 或 ~/.claude/...：")
        for item in bad:
            print("  " + item)
        sys.exit(1)
    print("路径卫生检查通过：没有发现硬编码盘符路径。")


if __name__ == "__main__":
    main()
