# -*- coding: utf-8 -*-
"""生成下载进度面板 dashboard.html。

用法：
    python scripts/dashboard.py --status-dir _lms --course "课程名" --open

面板读取同目录下的 download_status.js，每 3 秒自动刷新。
"""

import argparse
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TEMPLATE = ROOT / "templates" / "dashboard.html"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status-dir", default=str(ROOT / "_lms"))
    ap.add_argument("--course", default="课程")
    ap.add_argument("--status-file", default="download_status.js")
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    ap.add_argument("--out", default="")
    ap.add_argument("--open", action="store_true")
    args = ap.parse_args()

    status_dir = Path(args.status_dir).resolve()
    template = Path(args.template)
    if not template.exists():
        raise SystemExit(f"模板不存在：{template}")
    html = template.read_text(encoding="utf-8")
    html = html.replace("{{COURSE}}", args.course)
    html = html.replace("{{STATUS_FILE}}", args.status_file)
    out = Path(args.out) if args.out else status_dir / "dashboard.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"[ok] 面板已生成：{out}")
    if args.open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
