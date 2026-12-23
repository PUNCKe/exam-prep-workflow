import sys
from pathlib import Path

from _deps import ensure
ensure(["fitz", "pptx"], "提取 PPT/PDF")
import fitz  # noqa: E402
from pptx import Presentation  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "05_课件"


def extract(path, outdir):
    prs = Presentation(str(path))
    lines = [f"# {path.stem}", ""]
    for i, slide in enumerate(prs.slides, 1):
        lines.append(f"## 第{i}页")
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = "".join(r.text for r in para.runs).strip()
                    if text:
                        lines.append(text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                    if any(cells):
                        lines.append(" | ".join(cells))
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                lines.append(f"> 备注：{notes.replace(chr(10), ' ')}")
        lines.append("")

    out = outdir / (path.stem + ".md")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"[ok] {path.name} -> {out.name}（{len(prs.slides)} 页）")
    return out


def extract_pdf(path, outdir):
    doc = fitz.open(str(path))
    lines = [f"# {path.stem}", ""]
    for i, page in enumerate(doc, 1):
        lines.append(f"## 第{i}页")
        text = page.get_text("text").strip()
        if text:
            lines.append(text)
        lines.append("")
    doc.close()

    out = outdir / (path.stem + ".md")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"[ok] {path.name} -> {out.name}（{i} 页）")
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit("用法：python scripts/extract_ppt.py <文件或目录> [输出目录]")

    target = Path(sys.argv[1])
    outdir = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    outdir.mkdir(parents=True, exist_ok=True)

    if target.is_dir():
        files = sorted(
            list(target.glob("*.pptx"))
            + list(target.glob("*.ppt"))
            + list(target.glob("*.pdf"))
        )
    else:
        files = [target]
    if not files:
        sys.exit("没有找到 pptx 或 pdf 文件")

    for f in files:
        suffix = f.suffix.lower()
        if suffix == ".ppt":
            print(f"[skip] {f.name} 是旧版 .ppt，请先用 PowerPoint 另存为 .pptx")
            continue
        if suffix == ".pdf":
            extract_pdf(f, outdir)
            continue
        extract(f, outdir)


if __name__ == "__main__":
    main()
