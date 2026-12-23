# -*- coding: utf-8 -*-
"""Build course_index.md from course_config.json and course_manifest.csv."""

import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
CONFIG = ROOT / "course_config.json"
MANIFEST = ROOT / "course_manifest.csv"
INDEX = ROOT / "course_index.md"
PPT_DIR = ROOT / "05_课件"
NOTES_DIR = ROOT / "04_考点"


def load_config():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    return {
        "course": ROOT.name,
        "exam_date": "",
        "exam_time": "",
        "exam_place": "",
        "question_types": [],
    }


def read_rows():
    if not MANIFEST.exists():
        return []
    with open(MANIFEST, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def lecture_key(row):
    m = re.match(r"\s*(\d+)", row.get("lecture") or "")
    return (int(m.group(1)) if m else 0, row.get("date") or "")


def main():
    cfg = load_config()
    rows = sorted(read_rows(), key=lecture_key)
    course = cfg.get("course") or ROOT.name
    types = "、".join(cfg.get("question_types") or [])

    lines = [
        f"# {course}课程总表",
        "",
        f"更新时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        f"考试：{cfg.get('exam_date','')} {cfg.get('exam_time','')}，"
        f"{cfg.get('exam_place','')}；题型：{types}。",
        "",
        "## 视频与转写",
        "",
        "| 讲次 | 录制日期 | 主题 | 视频 | 音频 | 转写 | 考点 | 状态 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r.get('lecture','')} | {r.get('date','')} | {r.get('topic','')} "
            f"| {r.get('video','')} | {r.get('audio','')} | {r.get('transcript','')} "
            f"| {r.get('notes','')} | {r.get('status','')} |"
        )
    if not rows:
        lines.append("| 暂无 | | | | | | | |")

    lines += ["", "## 课件", ""]
    ppts = sorted(PPT_DIR.glob("*.md")) if PPT_DIR.exists() else []
    if ppts:
        for p in ppts:
            lines.append(f"- {p.name}")
    else:
        lines.append("暂无课件文本。")

    lines += ["", "## 考点文档", ""]
    docs = sorted(
        p for p in NOTES_DIR.glob("*.md") if not p.name.startswith("_")
    ) if NOTES_DIR.exists() else []
    if docs:
        for p in docs:
            lines.append(f"- {p.name}")
    else:
        lines.append("暂无考点文档。")

    INDEX.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[ok] 已更新 {INDEX}，{len(rows)} 行")


if __name__ == "__main__":
    main()
