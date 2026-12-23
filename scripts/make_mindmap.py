# -*- coding: utf-8 -*-
"""Generate XMind, offline HTML and Markdown mind maps from mindmap.json.

Usage:
    python scripts/make_mindmap.py "04_考点/mindmap.json" --outdir "04_考点" --name "社会学_考点思维导图"

JSON node format:
    {"title": "...", "p": "must|key|maybe|no|compare|info", "open": true, "children": [...]}
"""

import argparse
import html
import json
import os
import zipfile
from datetime import date
from xml.sax.saxutils import escape

PRIORITY_LABEL = {
    "must": "必考",
    "key": "重点",
    "maybe": "可能考",
    "no": "不考",
    "compare": "对比",
}
MARKER = {
    "must": "priority-1",
    "key": "priority-2",
    "maybe": "priority-3",
    "no": "priority-7",
    "compare": "priority-6",
}


def count_nodes(node):
    return 1 + sum(count_nodes(c) for c in node.get("children", []))


def md_lines(node, depth=0):
    label = PRIORITY_LABEL.get(node.get("p"), "")
    prefix = f"[{label}] " if label else ""
    lines = ["  " * depth + "- " + prefix + node.get("title", "")]
    for child in node.get("children", []):
        lines.extend(md_lines(child, depth + 1))
    return lines


def render_html(node, depth=0):
    p = node.get("p") or "info"
    label = PRIORITY_LABEL.get(node.get("p"), "")
    badge = f'<span class="badge b-{p}">{label}</span>' if label else ""
    open_attr = " open" if (depth == 0 or node.get("open")) else ""
    children = "".join(render_html(c, depth + 1) for c in node.get("children", []))
    inner = f'<div class="children">{children}</div>' if children else ""
    return (
        f'<details class="node p-{p}" data-p="{p}"{open_attr}>'
        f'<summary><span class="title">{html.escape(node.get("title", ""))}</span>{badge}</summary>'
        f"{inner}</details>"
    )


def xmind_topic(node, counter):
    counter[0] += 1
    tid = f"t{counter[0]}"
    title = escape(node.get("title", ""))
    p = node.get("p")
    marker = ""
    if p in MARKER:
        marker = f'<marker-refs><marker-ref marker-id="{MARKER[p]}"/></marker-refs>'
    kids = ""
    children = node.get("children", [])
    if children:
        kids = '<children><topics type="attached">'
        kids += "".join(xmind_topic(c, counter) for c in children)
        kids += "</topics></children>"
    return f'<topic id="{tid}"><title>{title}</title>{marker}{kids}</topic>'


def write_xmind(root, path):
    counter = [0]
    root_xml = xmind_topic(root, counter).replace(
        '<topic id="t1">',
        '<topic id="t1" structure-class="org.xmind.ui.map.unbalanced">',
        1,
    )
    content = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        '<xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0" '
        'xmlns:fo="http://www.w3.org/1999/XSL/Format" '
        'xmlns:svg="http://www.w3.org/2000/svg" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" version="2.0">'
        f'<sheet id="sheet1">{root_xml}<title>{escape(root.get("title","Sheet"))}</title></sheet>'
        "</xmap-content>"
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        '<xmap-styles xmlns="urn:xmind:xmap:xmlns:style:2.0" version="2.0"/>'
    )
    meta = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        '<meta xmlns="urn:xmind:xmap:xmlns:meta:2.0" version="2.0">'
        f"<Author><Name>exam-prep-workflow</Name></Author><Create>{date.today()}</Create>"
        f"<Modified>{date.today()}</Modified></meta>"
    )
    manifest = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        '<manifest xmlns="urn:xmind:xmap:xmlns:manifest:1.0">'
        '<file-entry full-path="content.xml" media-type="text/xml"/>'
        '<file-entry full-path="styles.xml" media-type="text/xml"/>'
        '<file-entry full-path="meta.xml" media-type="text/xml"/>'
        '<file-entry full-path="META-INF/" media-type=""/>'
        '<file-entry full-path="META-INF/manifest.xml" media-type="text/xml"/>'
        "</manifest>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("content.xml", content.encode("utf-8"))
        z.writestr("styles.xml", styles.encode("utf-8"))
        z.writestr("meta.xml", meta.encode("utf-8"))
        z.writestr("META-INF/manifest.xml", manifest.encode("utf-8"))


HTML_HEAD = '''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root{{--must:#c0392b;--key:#d35400;--maybe:#2471a3;--no:#7f8c8d;--compare:#7d3c98;--ink:#1f2933;--muted:#667085;--line:#d7dee8;--bg:#f4f6f9;--card:#fff}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif;line-height:1.6}}
header{{background:linear-gradient(135deg,#16324f,#245b8a);color:#fff;padding:24px 28px 20px}}
header h1{{margin:0 0 6px;font-size:25px}} header p{{margin:0;color:#d7e6f5;font-size:14px}}
.wrap{{max-width:1180px;margin:0 auto;padding:0 18px 50px}}
.toolbar{{position:sticky;top:0;z-index:20;display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:rgba(255,255,255,.96);border-bottom:1px solid var(--line);padding:10px 0;margin-bottom:12px}}
.toolbar input{{flex:1 1 220px;min-width:180px;padding:8px 12px;border:1px solid var(--line);border-radius:8px;font:inherit;outline:none}}
button{{border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:8px;padding:7px 11px;font:inherit;font-size:13px;cursor:pointer}}
button:hover{{background:#eef4fa}} button.primary{{background:#245b8a;color:#fff;border-color:#245b8a}}
.legend{{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;color:var(--muted);margin-bottom:10px}}
.legend span{{display:inline-flex;align-items:center;gap:5px}}
.dot{{width:9px;height:9px;border-radius:50%;display:inline-block}}
.d-must{{background:var(--must)}} .d-key{{background:var(--key)}} .d-maybe{{background:var(--maybe)}} .d-no{{background:var(--no)}} .d-compare{{background:var(--compare)}}
.stats{{color:var(--muted);font-size:12px;margin-left:auto}}
.root-label{{display:flex;flex-wrap:wrap;align-items:baseline;gap:10px;padding:4px 8px 10px;border-bottom:1px solid var(--line);margin-bottom:8px}}
.root-label strong{{font-size:17px;color:#16324f}} .root-label span{{color:var(--muted);font-size:12px}}
.tree{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 18px;box-shadow:0 8px 24px rgba(22,50,79,.06)}}
details.node{{margin:1px 0}}
details.node>summary{{list-style:none;cursor:pointer;padding:4px 8px 4px 10px;border-left:3px solid transparent;border-radius:6px;display:flex;align-items:baseline;gap:8px}}
details.node>summary::-webkit-details-marker{{display:none}}
details.node>summary::before{{content:"▸";color:#98a2b3;font-size:11px;width:12px;flex:0 0 12px;transform:translateY(-1px)}}
details.node[open]>summary::before{{content:"▾"}}
details.node>summary:hover{{background:#f1f5fa}}
.title{{font-size:14px}}
.badge{{font-size:10.5px;color:#fff;padding:0 6px;border-radius:999px;line-height:1.7;white-space:nowrap;flex:0 0 auto}}
.b-must{{background:var(--must)}} .b-key{{background:var(--key)}} .b-maybe{{background:var(--maybe)}} .b-no{{background:var(--no)}} .b-compare{{background:var(--compare)}}
.p-must>summary{{border-left-color:var(--must)}} .p-key>summary{{border-left-color:var(--key)}} .p-maybe>summary{{border-left-color:var(--maybe)}} .p-no>summary{{border-left-color:var(--no)}} .p-compare>summary{{border-left-color:var(--compare)}}
.p-must>summary>.title{{font-weight:700}} .p-key>summary>.title{{font-weight:600}} .p-no>summary>.title{{color:#8a949f}}
.children{{margin-left:17px;padding-left:12px;border-left:1px dashed #cbd5e1}}
.hidden{{display:none!important}}
footer{{color:var(--muted);font-size:12px;text-align:center;padding:24px 0 8px}}
@media(max-width:640px){{header{{padding:20px 18px}} header h1{{font-size:21px}} .tree{{padding:10px}} .title{{font-size:13px}}}}
@media print{{body{{background:#fff}} header{{background:#fff;color:#000;border-bottom:2px solid #000}} header p{{color:#333}} .toolbar,.legend,footer{{display:none}} .wrap{{max-width:none;padding:0}} .tree{{border:none;box-shadow:none;padding:0}} details.node{{break-inside:avoid}}}}
</style></head><body>
<header><h1>{title}</h1><p>{subtitle}</p></header>
<div class="wrap">
<div class="toolbar">
<input id="q" type="search" placeholder="搜索考点">
<button class="primary" onclick="expandAll()">展开全部</button>
<button onclick="collapseAll()">收起全部</button>
<button onclick="filterPriority('must')">只看必考</button>
<button onclick="filterPriority('key')">只看重点</button>
<button onclick="resetAll()">重置</button>
<button onclick="printAll()">打印 / PDF</button>
<span class="stats" id="stats"></span>
</div>
<div class="legend"><span><i class="dot d-must"></i>必考</span><span><i class="dot d-key"></i>重点</span><span><i class="dot d-maybe"></i>可能考</span><span><i class="dot d-no"></i>不考</span><span><i class="dot d-compare"></i>对比</span></div>
<div class="tree" id="tree">
'''

HTML_TAIL = '''
</div><footer>由 exam-prep-workflow 生成 · {date}</footer></div>
<script>
const allDetails=Array.from(document.querySelectorAll('details.node'));
document.getElementById('stats').textContent='节点 '+allDetails.length+' 个';
function ownTitle(d){const s=d.querySelector(':scope > summary .title');return s?s.textContent:''}
function showAncestors(d){let p=d.parentElement.closest('details');while(p){p.classList.remove('hidden');p.open=true;p=p.parentElement.closest('details')}}
function showDescendants(d){d.querySelectorAll('details').forEach(x=>x.classList.remove('hidden'))}
function resetVisibility(){allDetails.forEach(d=>d.classList.remove('hidden'))}
function expandAll(){resetVisibility();allDetails.forEach(d=>d.open=true)}
function collapseAll(){resetVisibility();allDetails.forEach(d=>d.open=false);allDetails.filter(d=>d.parentElement.closest('details')===null).forEach(d=>d.open=true)}
function applyFilter(pred){resetVisibility();allDetails.forEach(d=>{d.open=false;d.classList.add('hidden')});const m=allDetails.filter(pred);m.forEach(d=>{d.classList.remove('hidden');showAncestors(d);showDescendants(d);d.open=true})}
function filterPriority(p){applyFilter(d=>d.dataset.p===p||(p==='key'&&d.dataset.p==='must'))}
function resetAll(){document.getElementById('q').value='';resetVisibility();allDetails.forEach(d=>d.open=false);allDetails.filter(d=>d.parentElement.closest('details')===null).forEach(d=>d.open=true)}
document.getElementById('q').addEventListener('input',function(){const q=this.value.trim().toLowerCase();if(!q){resetAll();return}applyFilter(d=>ownTitle(d).toLowerCase().includes(q))});
function printAll(){expandAll();window.print()}
window.onbeforeprint=expandAll;
</script></body></html>
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json_path")
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--name", default=None)
    ap.add_argument("--subtitle", default="")
    args = ap.parse_args()

    data = json.loads(open(args.json_path, encoding="utf-8").read())
    outdir = args.outdir or os.path.dirname(os.path.abspath(args.json_path))
    os.makedirs(outdir, exist_ok=True)
    name = args.name or data.get("title", "考点思维导图")
    base = os.path.join(outdir, name)
    title = data.get("title", "考点思维导图")
    subtitle = args.subtitle or f"{count_nodes(data)} 个节点"
    today = date.today().isoformat()

    lines = [f"# {title}", "", f"生成日期：{today}", ""]
    lines.extend(md_lines(data))
    open(base + ".md", "w", encoding="utf-8").write("\n".join(lines) + "\n")

    body = (
        f'<div class="root-label"><strong>{html.escape(title)}</strong>'
        f"<span>{html.escape(subtitle)}</span></div>"
        + "".join(render_html(c, 1) for c in data.get("children", []))
    )
    html_text = HTML_HEAD.format(title=html.escape(title), subtitle=html.escape(subtitle))
    html_text += body + HTML_TAIL.replace("{date}", today)
    open(base + ".html", "w", encoding="utf-8").write(html_text)

    write_xmind(data, base + ".xmind")

    print(f"nodes={count_nodes(data)}")
    for ext in (".md", ".html", ".xmind"):
        print(base + ext, os.path.getsize(base + ext))


if __name__ == "__main__":
    main()
