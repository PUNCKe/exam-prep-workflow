# -*- coding: utf-8 -*-
"""Create a new course exam-prep workspace from the skill templates."""

import argparse
import json
import shutil
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_ROOT / "templates"
SCRIPTS = SKILL_ROOT / "scripts"

DIRS = [
    "01_视频",
    "02_音频",
    "03_转写",
    "04_考点",
    "05_课件",
    "06_教材",
    "07_试卷",
    "_lms",
    "_batch",
    "scripts",
    "templates",
]

MANIFEST_HEADER = "lecture,date,topic,video,audio,transcript,notes,status,updated\n"

GLOSSARY = "# 错误写法\t正确写法\n# 每行两列，用 Tab 分隔；示例：\n# 撒皮尔沃夫\t萨丕尔-沃尔夫\n"


def render(template_path, values):
    text = template_path.read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("course_dir", help="课程根目录，例如 ./社会学概论")
    ap.add_argument("--course-name", required=True)
    ap.add_argument("--exam-date", required=True, help="考试日期，例如 2026-12-20")
    ap.add_argument("--exam-time", default="待定")
    ap.add_argument("--exam-place", default="待定")
    ap.add_argument("--question-types", default="填空,名词解释,简答,论述")
    ap.add_argument("--lms-course-id", default="", help="西交 LMS 课程 ID，可在课程页地址 /course/<ID>/ 里看到")
    ap.add_argument("--force", action="store_true", help="目录已存在时仍然写入")
    args = ap.parse_args()

    root = Path(args.course_dir).resolve()
    if root.exists() and any(root.iterdir()) and not args.force:
        sys.exit(f"目录已存在且不为空：{root}\n加 --force 覆盖模板文件。")
    root.mkdir(parents=True, exist_ok=True)

    for d in DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)

    # Copy scripts and templates.
    for src in sorted(SCRIPTS.glob("*.py")):
        shutil.copy2(src, root / "scripts" / src.name)
    readme = SCRIPTS / "README.md"
    if readme.exists():
        shutil.copy2(readme, root / "scripts" / "README.md")
    for src in sorted(TEMPLATES.glob("*.md")) + sorted(TEMPLATES.glob("*.json")) + sorted(TEMPLATES.glob("*.html")):
        shutil.copy2(src, root / "templates" / src.name)

    config = {
        "course": args.course_name,
        "exam_date": args.exam_date,
        "exam_time": args.exam_time,
        "exam_place": args.exam_place,
        "question_types": [x.strip() for x in args.question_types.split(",") if x.strip()],
        "lms_course_id": args.lms_course_id,
    }
    (root / "course_config.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    (root / "course_manifest.csv").write_text(MANIFEST_HEADER, encoding="utf-8")
    (root / "glossary.tsv").write_text(GLOSSARY, encoding="utf-8")
    (root / "_batch" / "name_map.json").write_text("{}\n", encoding="utf-8")

    index = (
        f"# {args.course_name}课程总表\n\n"
        f"考试：{args.exam_date} {args.exam_time}，{args.exam_place}；"
        f"题型：{args.question_types}。\n\n"
        "## 状态\n\n暂无素材。\n"
    )
    (root / "course_index.md").write_text(index, encoding="utf-8")

    values = {
        "课程名": args.course_name,
        "考试日期": args.exam_date,
        "考试时间": args.exam_time,
        "考试地点": args.exam_place,
        "题型": args.question_types,
        "老师对考试范围或总览的说明": "待补充",
    }
    claude_tpl = TEMPLATES / "CLAUDE模板.md"
    if claude_tpl.exists():
        (root / "CLAUDE.md").write_text(render(claude_tpl, values), encoding="utf-8")

    handoff = (
        f"# {args.course_name} 新对话交接\n\n"
        f"考试：{args.exam_date} {args.exam_time}，{args.exam_place}\n"
        f"题型：{args.question_types}\n\n"
        "## 已完成\n\n- 课程库已建立，等待素材入库。\n\n"
        "## 下一步\n\n1. 把视频、PPT、教材、往年题放进对应目录；"
        "西交 LMS 录屏用 `python scripts/lms_login.py` 登录，"
        "`python scripts/lms_prepare_course.py --course-id <ID>` 解析直链，"
        "`python scripts/lms_download.py` 下载，`python scripts/batch_watch.py` 自动转写。\n"
        "2. 本地视频用 `python scripts/ingest.py --file ...` 入库。\n"
        "3. 转写后用 `python scripts/clean.py` 纠错。\n"
        "4. 全自动：`python scripts/auto_pipeline.py --course-id <ID> --open`"
        "（解析、下载、边下边转写、纠错、刷新面板和索引）；循环监听新课加 `--loop-min 30`。\n"
        "5. 按逐讲提炼、总表、模拟卷、思维导图的顺序推进。\n"
    )
    (root / "_交接_新对话起点.md").write_text(handoff, encoding="utf-8")

    print(f"[ok] 课程库已建立：{root}")
    print("目录：", "、".join(DIRS))
    print("下一步：把素材放进对应目录，运行 python scripts/ingest.py --help")


if __name__ == "__main__":
    main()
