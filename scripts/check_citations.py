# -*- coding: utf-8 -*-
"""Check dated citations in 04_考点 against timestamps in 03_转写.

Usage:
    python scripts/check_citations.py "./社会学概论"
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
TRANS_DIR = ROOT / "03_转写"
NOTES_DIR = ROOT / "04_考点"

SEG_RE = re.compile(
    r"^\[(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?\s*-->\s*(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?\]\s*(.*)$"
)
FILE_DATE_RE = re.compile(r"(20\d{2})-(\d{2})-(\d{2})")
FILE_SHORT_DATE_RE = re.compile(r"[_\-](\d{2})-(\d{2})[_\-]")
CITE_RE = re.compile(
    r"【[^】]{0,12}?(20\d{2}-\d{2}-\d{2}|\d{2}-\d{2})(?:[上中下二三四五])?\s*"
    r"(\d{2}):(\d{2}):(\d{2})(?:\s*至\s*(\d{2}):(\d{2}):(\d{2}))?】"
)


def sec(h, m, s):
    return int(h) * 3600 + int(m) * 60 + int(s)


def load_transcripts():
    dates = defaultdict(list)
    if not TRANS_DIR.exists():
        return dates
    paths = []
    for path in sorted(TRANS_DIR.glob("*.txt")):
        if path.name.endswith("_clean.txt"):
            paths.append(path)
        else:
            clean = path.with_name(path.stem + "_clean.txt")
            if not clean.exists():
                paths.append(path)
    for path in paths:
        m = FILE_DATE_RE.search(path.name)
        if m:
            label = f"{m.group(2)}-{m.group(3)}"
        else:
            m = FILE_SHORT_DATE_RE.search(path.name)
            if not m:
                continue
            label = f"{m.group(1)}-{m.group(2)}"
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            sm = SEG_RE.match(line.strip())
            if not sm:
                continue
            start = sec(sm.group(1), sm.group(2), sm.group(3))
            end = sec(sm.group(4), sm.group(5), sm.group(6))
            dates[label].append((start, end, sm.group(7), path.name))
    return dates


def norm_date(raw):
    if len(raw) == 10:
        return raw[5:]
    return raw


def check_file(path, dates):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    total = dated = undated = bad = 0
    problems = []
    for i, line in enumerate(lines, 1):
        for m in CITE_RE.finditer(line):
            total += 1
            label = norm_date(m.group(1))
            start = sec(m.group(2), m.group(3), m.group(4))
            dated += 1
            segs = dates.get(label, [])
            ok = any(s - 1 <= start <= e + 1 for s, e, _, _ in segs)
            if not ok:
                bad += 1
                problems.append((i, label, m.group(0), len(segs)))
        # bare time citations cannot be checked by date
        undated += len(re.findall(r"【\d{2}:\d{2}:\d{2}", line))
    return total, dated, undated, bad, problems


def main():
    dates = load_transcripts()
    if not dates:
        sys.exit(f"没有找到带日期的转写稿：{TRANS_DIR}")
    grand = 0
    for path in sorted(NOTES_DIR.glob("*.md")):
        total, dated, undated, bad, problems = check_file(path, dates)
        if total == 0 and undated == 0:
            continue
        print(f"== {path.name} | citations {total} | dated {dated} | bare {undated} | BAD {bad}")
        for line_no, label, cite, nsegs in problems[:30]:
            print(f"   L{line_no} {label} {cite} | segments_for_date={nsegs}")
        grand += bad
    print(f"GRAND BAD {grand}")
    if grand:
        sys.exit(1)


if __name__ == "__main__":
    main()
