# -*- coding: utf-8 -*-
"""生成转写进度面板 _batch/transcribe_dashboard.html。

用法（在课程根目录）：
    python scripts/transcribe_dashboard.py [--status-dir _batch] [--course "课程名"] [--open]

面板读取同目录下的 transcribe_status.js，每 3 秒自动刷新。
transcribe_status.js 由 scripts/transcribe_status_loop.py 写入。
"""

import argparse
import json
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TEMPLATE = ROOT / "templates" / "transcribe_dashboard.html"


def course_name():
    cfg = ROOT / "course_config.json"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8")).get("course") or ROOT.name
        except Exception:
            pass
    return ROOT.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status-dir", default=str(ROOT / "_batch"))
    ap.add_argument("--course", default="")
    ap.add_argument("--status-file", default="transcribe_status.js")
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    ap.add_argument("--out", default="")
    ap.add_argument("--open", action="store_true")
    args = ap.parse_args()

    status_dir = Path(args.status_dir).resolve()
    template = Path(args.template)
    if not template.exists():
        raise SystemExit(f"模板不存在：{template}")
    html = template.read_text(encoding="utf-8")
    html = html.replace("{{COURSE}}", args.course or course_name())
    html = html.replace("{{STATUS_FILE}}", args.status_file)
    out = Path(args.out) if args.out else status_dir / "transcribe_dashboard.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"[ok] 面板已生成：{out}")
    if args.open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
