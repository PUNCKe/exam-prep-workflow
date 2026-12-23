import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GLOSSARY = ROOT / "glossary.tsv"
LINE_RE = re.compile(
    r"^\[(\d\d):(\d\d):([\d.]+) --> (\d\d):(\d\d):([\d.]+)\]\s*(.*)$"
)


def load_glossary():
    pairs = []
    if not GLOSSARY.exists():
        return pairs
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0].strip():
            pairs.append((parts[0], parts[1]))
    pairs.sort(key=lambda p: -len(p[0]))
    return pairs


def to_seconds(h, m, s):
    return int(h) * 3600 + int(m) * 60 + float(s)


def fmt(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def main():
    if len(sys.argv) < 2:
        sys.exit("用法：python scripts/clean.py <转写稿.txt>")
    src = Path(sys.argv[1])
    if not src.exists():
        sys.exit(f"文件不存在：{src}")

    pairs = load_glossary()
    segments = []
    clean_lines = []
    changed = 0

    for line in src.read_text(encoding="utf-8").splitlines():
        m = LINE_RE.match(line)
        if not m:
            clean_lines.append(line)
            continue
        text = m.group(7)
        fixed = text
        for wrong, right in pairs:
            fixed = fixed.replace(wrong, right)
        if fixed != text:
            changed += 1
        clean_lines.append(line[:m.start(7)] + fixed)
        segments.append((to_seconds(*m.group(1, 2, 3)), to_seconds(*m.group(4, 5, 6)), fixed))

    clean_path = src.with_name(src.stem + "_clean.txt")
    clean_path.write_text("\n".join(clean_lines) + "\n", encoding="utf-8")

    paras = []
    cur_start = None
    buf = []
    prev_end = None
    for start, end, text in segments:
        if cur_start is None:
            cur_start = start
        if buf and (start - cur_start >= 45 or start - prev_end > 2.5):
            paras.append((cur_start, "".join(buf)))
            cur_start = start
            buf = []
        buf.append(text)
        prev_end = end
    if buf:
        paras.append((cur_start, "".join(buf)))

    readable = src.with_name(src.stem + "_readable.md")
    out = [
        f"# {src.stem} 可读转写稿",
        "",
        f"> 由 clean.py 自动生成，源文件 `{src.name}`。术语替换 {changed} 处。",
        "",
    ]
    for start, text in paras:
        out.append(f"**[{fmt(start)}]** {text}")
        out.append("")
    readable.write_text("\n".join(out), encoding="utf-8")

    print(f"[ok] 纠错稿：{clean_path.name}（替换 {changed} 处）")
    print(f"[ok] 可读稿：{readable.name}（{len(paras)} 段）")


if __name__ == "__main__":
    main()
