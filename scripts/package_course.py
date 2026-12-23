# -*- coding: utf-8 -*-
"""Package exam-prep deliverables into a dated zip."""

import argparse
import os
import zipfile
from datetime import datetime
from pathlib import Path

EXTS_DOC = {".md", ".docx"}
EXTS_MAP = {".xmind", ".html"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("course_dir")
    ap.add_argument("--out", help="输出 zip 路径")
    args = ap.parse_args()

    root = Path(args.course_dir).resolve()
    notes = root / "04_考点"
    if not notes.exists():
        raise SystemExit(f"没有 04_考点 目录：{notes}")

    out = Path(args.out) if args.out else root.parent / f"{root.name}_最终版_{datetime.now():%Y-%m-%d}.zip"
    entries = []
    for p in sorted(notes.iterdir()):
        if not p.is_file() or p.name.startswith("_"):
            continue
        if p.suffix.lower() in EXTS_DOC:
            entries.append((p, f"01_考点文档/{p.name}"))
        elif p.suffix.lower() in EXTS_MAP:
            entries.append((p, f"02_思维导图/{p.name}"))
    for name in ("course_index.md", "course_manifest.csv", "glossary.tsv", "course_config.json"):
        p = root / name
        if p.exists():
            entries.append((p, f"03_配置/{name}"))
    for p in [root / "00_先看这里_使用说明.md", root / "00_先看这里_使用说明.docx"]:
        if p.exists():
            entries.append((p, p.name))
    if not entries:
        raise SystemExit("没有可打包的文件。")

    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src, arc in entries:
            z.write(src, arc)

    with zipfile.ZipFile(out) as z:
        bad = z.testzip()
        count = len(z.namelist())
    print(f"[ok] {out}")
    print(f"files={count} testzip={bad} size={out.stat().st_size}")


if __name__ == "__main__":
    main()
