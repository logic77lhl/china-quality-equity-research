# -*- coding: utf-8 -*-
"""极简 Markdown → HTML（支持标题、引用、列表、表格、粗体、行内代码），用于把报告渲染成可预览的单页。"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

CSS = """
:root{--ink:#1c2330;--muted:#5b6675;--line:#dfe5ec;--bg:#f6f8fb;--card:#fff;--brand:#14508c;--brand2:#e8f0f9;--warn:#8a5a00;--warnbg:#fff7e6}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.75 "Microsoft YaHei","PingFang SC","Segoe UI",Arial,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:28px 22px 60px}
h1{font-size:26px;line-height:1.35;margin:6px 0 18px;color:var(--brand)}
h2{font-size:19px;margin:34px 0 12px;padding-left:10px;border-left:4px solid var(--brand)}
h3{font-size:16px;margin:26px 0 8px;color:#123f70}
p{margin:8px 0}
blockquote{margin:8px 0;padding:9px 14px;background:var(--brand2);border-left:3px solid #9db9d8;border-radius:4px;color:#243b55;font-size:14px}
blockquote p{margin:4px 0}
ul,ol{margin:8px 0 8px 22px;padding:0}
li{margin:4px 0}
code{background:#eef2f7;border:1px solid #dde5ee;border-radius:4px;padding:0 4px;font:13px/1.5 Consolas,"Courier New",monospace;color:#0f3d70}
table{border-collapse:collapse;width:100%;background:var(--card);margin:10px 0 18px;font-size:13px;box-shadow:0 1px 2px rgba(20,50,90,.06)}
th,td{border:1px solid var(--line);padding:5px 8px;vertical-align:top;text-align:left}
th{background:#eef3f9;color:#17395f;font-weight:600;white-space:nowrap}
td[align="right"],th[align="right"]{text-align:right;white-space:nowrap}
tbody tr:nth-child(even){background:#fafcfe}
tbody tr:hover{background:#f1f6fc}
.note{color:var(--muted);font-size:13px}
.wrap>table:first-of-type{font-size:14px}
@media (max-width:820px){table{display:block;overflow-x:auto;white-space:nowrap}}
"""


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return s


def convert(md: str, title: str | None = None) -> str:
    lines = md.replace("\r\n", "\n").split("\n")
    if not title:
        _m = re.search(r"^#\s+(.+)$", md, re.M)
        title = _m.group(1).strip() if _m else "报告"
    title = html.escape(title, quote=False)
    out, i, n = [], 0, len(lines)
    in_ul = in_ol = in_bq = False

    def close_lists():
        nonlocal in_ul, in_ol, in_bq
        if in_ul:
            out.append("</ul>"); in_ul = False
        if in_ol:
            out.append("</ol>"); in_ol = False
        if in_bq:
            out.append("</blockquote>"); in_bq = False

    while i < n:
        line = lines[i]
        s = line.strip()
        # table
        if s.startswith("|") and i + 1 < n and re.match(r"^\s*\|[\s:\-|]+\|\s*$", lines[i + 1]):
            close_lists()
            header = [c.strip() for c in s.strip("|").split("|")]
            aligns = []
            for c in lines[i + 1].strip().strip("|").split("|"):
                c = c.strip()
                aligns.append("right" if c.endswith(":") and not c.startswith(":") else "left")
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append("<table><thead><tr>")
            for j, h in enumerate(header):
                al = aligns[j] if j < len(aligns) else "left"
                out.append(f'<th align="{al}">{inline(h)}</th>')
            out.append("</tr></thead><tbody>")
            for r in rows:
                out.append("<tr>")
                for j in range(len(header)):
                    cell = r[j] if j < len(r) else ""
                    al = aligns[j] if j < len(aligns) else "left"
                    out.append(f'<td align="{al}">{inline(cell)}</td>')
                out.append("</tr>")
            out.append("</tbody></table>")
            continue
        # headings
        if s.startswith("### "):
            close_lists(); out.append(f"<h3>{inline(s[4:])}</h3>")
        elif s.startswith("## "):
            close_lists(); out.append(f"<h2>{inline(s[3:])}</h2>")
        elif s.startswith("# "):
            close_lists(); out.append(f"<h1>{inline(s[2:])}</h1>")
        elif s.startswith("> "):
            if in_ul or in_ol:
                close_lists()
            if not in_bq:
                out.append("<blockquote>"); in_bq = True
            txt = s[2:]
            if txt.strip():
                out.append(f"<p>{inline(txt)}</p>")
        elif re.match(r"^- ", s):
            if in_bq or in_ol:
                close_lists()
            if not in_ul:
                out.append("<ul>"); in_ul = True
            out.append(f"<li>{inline(s[2:])}</li>")
        elif re.match(r"^\d+\. ", s):
            if in_bq or in_ul:
                close_lists()
            if not in_ol:
                out.append("<ol>"); in_ol = True
            out.append(f"<li>{inline(re.sub(r'^\d+\. ', '', s))}</li>")
        elif s == "":
            close_lists()
        else:
            close_lists()
            out.append(f"<p>{inline(s)}</p>")
        i += 1
    close_lists()
    body = "\n".join(out)
    return f"<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n<title>{title}</title>\n<style>{CSS}</style>\n</head>\n<body>\n<div class=\"wrap\">\n{body}\n</div>\n</body>\n</html>\n"


if __name__ == "__main__":
    src = Path(sys.argv[1]); dst = Path(sys.argv[2])
    dst.write_text(convert(src.read_text(encoding="utf-8")), encoding="utf-8")
    print("written", dst, dst.stat().st_size)
