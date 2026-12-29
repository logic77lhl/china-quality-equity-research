# -*- coding: utf-8 -*-
"""把 AI_HANDOFF 下的 Markdown 与 registry.json 渲染成手机可读的自包含 HTML。

用法（在仓库根或任意目录运行均可）：
    python AI_HANDOFF/build_html.py

产物固定写到仓库 `本期交付/AI协作与交接记录.html`（该目录会被 daily-delivery.yml 部署到 Pages，
因此手机浏览器可直接打开，无需 GitHub 仓库权限以外的配置；若 AI_HANDOFF 在私有仓使用，HTML 也不会外流）。
纯 Python 标准库，无第三方依赖。注意本脚本不执行任何外部代码，只做文本转换。
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
OUT_HTML = REPO / "本期交付" / "AI协作与交接记录.html"
GH_BLOB = "https://github.com/logic77lhl/china-quality-equity-research/blob/main/AI_HANDOFF/"
GH_SITE_INDEX = "https://logic77lhl.github.io/china-quality-equity-research/"

CORE_DOCS = [
    ("state", "当前状态", "CURRENT_STATE.md"),
    ("handoff", "时间线总表", "HANDOFF_LOG.md"),
    ("protocol", "规范与红线", "PROTOCOL.md"),
    ("repomap", "仓库地图", "REPO_MAP.md"),
    ("audit", "整仓复核报告", "AUDIT_2026-12-27.md"),
    ("readme", "目录说明", "README.md"),
]


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def inline_md(s: str) -> str:
    # 先整行 escape，再处理有限的安全标记
    out = esc(s)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)

    def _link(m):
        txt, url = m.group(1), m.group(2)
        if url.startswith(("https://", "http://")):
            return f'<a href="{esc(url)}" target="_blank" rel="noopener">{txt}</a>'
        return txt  # 本地相对链接不在 HTML 内直链（尤其是 .md），避免死链

    out = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, out)
    return out


def md_to_html(md: str) -> str:
    lines = md.splitlines()
    blocks, i = [], 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1  # skip closing ```
            blocks.append("<pre><code>" + esc("\n".join(buf)) + "</code></pre>")
            continue
        if re.match(r"^\s*\|", line) and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            def cells(row):
                parts = row.strip().strip("|").split("|")
                return [p.strip() for p in parts]
            heads = cells(line)
            i += 2
            rows = []
            while i < len(lines) and re.match(r"^\s*\|", lines[i]):
                rows.append(cells(lines[i]))
                i += 1
            thead = "<thead><tr>" + "".join(f"<th>{inline_md(c)}</th>" for c in heads) + "</tr></thead>"
            body_rows = []
            for r in rows:
                if len(r) < len(heads):
                    r = r + [""] * (len(heads) - len(r))
                body_rows.append("<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in r[:len(heads)]) + "</tr>")
            blocks.append('<div class="twrap"><table>' + thead + "<tbody>" + "".join(body_rows) + "</tbody></table></div>")
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            level = min(len(m.group(1)) + 1, 4)
            blocks.append(f"<h{level}>{inline_md(m.group(2))}</h{level}>")
            i += 1
            continue
        if line.startswith("> "):
            blocks.append(f"<blockquote>{inline_md(line[2:])}</blockquote>")
            i += 1
            continue
        if re.match(r"^\s*[-*]\s+", line):
            items = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append("<li>" + inline_md(re.sub(r"^\s*[-*]\s+", "", lines[i])) + "</li>")
                i += 1
            blocks.append("<ul>" + "".join(items) + "</ul>")
            continue
        if not line.strip():
            i += 1
            continue
        blocks.append(f"<p>{inline_md(line)}</p>")
        i += 1
    return "\n".join(blocks)


def meta_rows(text: str) -> dict:
    """提取 entry 首个 Markdown 表格里的键值，供卡片头部展示。"""
    info = {}
    for line in text.splitlines()[:22]:
        if line.strip().startswith("|") and "`" in line:
            cols = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
            if len(cols) >= 2:
                info[cols[0]] = line.strip().strip("|").split("|")[1].strip()
    return info


def build() -> Path:
    reg = json.loads((HERE / "registry.json").read_text(encoding="utf-8"))
    entries = reg["entries"]
    latest_dates = entries[-1].get("dates", "") if entries else ""

    doc_sections, nav_items = [], []
    for key, title, fname in CORE_DOCS:
        p = HERE / fname
        if not p.exists():
            continue
        body = md_to_html(p.read_text(encoding="utf-8"))
        gh = GH_BLOB + quote(fname)
        doc_sections.append(
            f'<section class="doc-card" id="sec-{key}" data-search="{esc((title + p.read_text(encoding="utf-8")).lower())}">'
            f'<div class="doc-head"><b>{esc(title)}</b><a href="{esc(gh)}" target="_blank" rel="noopener">GitHub 原文 ↗</a></div>'
            f'<details><summary>展开</summary><div class="md">{body}</div></details></section>'
        )
        nav_items.append(f'<a href="#sec-{key}">{esc(title.split("（")[0])}</a>')

    entry_cards = []
    # 页面展示倒序（最新在最前），默认只显示最近 3 条；registry 保留追加顺序
    for idx, e in enumerate(reversed(entries)):
        rel = e["entry_file"]
        text = (HERE / rel).read_text(encoding="utf-8")
        body = md_to_html(text)
        gh = GH_BLOB + quote(rel)
        status = esc(e.get("status", ""))
        tool = esc(e.get("ai_tool", ""))
        model = esc(e.get("model", ""))
        dev = esc(e.get("device_label", ""))
        dates = esc(e.get("dates", ""))
        summary = esc(e.get("summary", ""))
        commits = ", ".join(f"{esc(k)}: {esc(v)}" for k, v in (e.get("commits") or {}).items())
        plain = esc(text.lower() + " " + tool.lower() + " " + model.lower() + " " + e["id"].lower())
        extra = " extra" if idx >= 3 else ""
        card = (
            f'<article class="entry{extra}" id="entry-{esc(e["id"])}" data-eid="{esc(e["id"])}" data-search="{plain}">'
            f'<details><summary><span class="etitle">{esc(e["title"])}</span>'
            f'<span class="emet">{dates} ｜ {tool}</span></summary>'
            f'<div class="ebody"><div class="badges">'
            f'<span>AI：{tool}</span><span>模型：{model}</span><span>设备：{dev}</span>'
            f'<span class="badge-wide">提交：{commits or "本地/未推送提交"}</span></div>'
            f'<p class="summary">{summary}</p>{body}'
            f'<p class="ghlink"><a href="{esc(gh)}" target="_blank" rel="noopener">在 GitHub 查看本篇原文（{esc(rel)}）↗</a></p>'
            f'</div></details></article>'
        )
        entry_cards.append(card)

    # 页脚免责声明所需的日期：价格截至取 company_cards.json，财报期取 periods.json 的 current
    price_as_of, period = "—", "—"
    try:
        _cards = json.loads((REPO / "data" / "company_cards.json").read_text(encoding="utf-8"))
        price_as_of = _cards.get("price_as_of") or _cards.get("as_of") or "—"
    except Exception:  # noqa: BLE001
        pass
    try:
        _periods = json.loads((REPO / "pipeline" / "research-system" / "config" / "periods.json").read_text(encoding="utf-8"))
        period = _periods.get("current") or "—"
    except Exception:  # noqa: BLE001
        pass

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>观企 · AI 协作与交接记录</title>
<style>
:root{{--bg:#f5f7fa;--card:#fff;--ink:#1d2939;--sub:#667085;--line:#e4e7ec;--brand:#1d5fd6;--soft:#eef4ff}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}}
.wrap{{max-width:980px;margin:0 auto;padding:18px 14px 60px}}
header.top{{background:var(--card);border:1px solid var(--line);border-top:3px solid var(--brand);border-radius:12px;padding:16px 18px;margin-bottom:12px}}
header.top h1{{margin:0 0 5px;font-size:21px}}header.top p{{margin:3px 0;font-size:12.5px;color:var(--sub)}}
header.top a{{color:var(--brand);text-decoration:none}}
.toolbar{{position:sticky;top:0;z-index:5;background:var(--bg);padding:8px 0 10px}}
.toolbar input{{width:100%;padding:11px 13px;border:1px solid #cfd8e3;border-radius:10px;font-size:15px;background:#fff}}
.nav{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}}
.nav a{{background:var(--soft);color:var(--brand);text-decoration:none;font-size:12px;padding:4px 9px;border-radius:999px}}
.nav a.home{{background:#e8f6ef;color:#067647}}
h2.sec{{font-size:18px;margin:22px 0 10px}}
.doc-card,.entry{{background:var(--card);border:1px solid var(--line);border-radius:12px;margin-bottom:10px;overflow:hidden}}
.doc-head{{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 13px;font-size:14px}}
.doc-head a,.ghlink a{{color:var(--brand);font-size:12px;text-decoration:none;word-break:break-all}}
details summary{{cursor:pointer;list-style:none}}
details summary::-webkit-details-marker{{display:none}}
.doc-card details summary{{padding:0 13px 9px;color:var(--sub);font-size:12.5px}}
.entry details summary{{padding:12px 14px}}
.entry details[open] summary{{border-bottom:1px solid var(--line);background:#fafbff}}
.etitle{{display:block;font-weight:600;font-size:15px}}
.emet{{display:block;color:var(--sub);font-size:12px;margin-top:3px}}
.ebody,.doc-card details .md{{padding:12px 14px}}
.badges{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}}
.badges span{{background:var(--soft);color:#344054;border-radius:6px;padding:3px 8px;font-size:12px;word-break:break-all}}
.summary{{font-weight:500;color:#243b64}}
.md h2{{font-size:17px;margin:16px 0 8px}}.md h3{{font-size:15px;margin:14px 0 6px}}.md h4{{font-size:14px;margin:12px 0 4px}}
.md p{{margin:6px 0}}.md ul{{margin:6px 0;padding-left:20px}}.md li{{margin:3px 0}}
.md blockquote{{margin:8px 0;padding:6px 10px;border-left:3px solid var(--brand);background:#f8faff;color:#344054}}
.md pre{{background:#101828;color:#e4e7ec;padding:12px;border-radius:8px;overflow-x:auto;font-size:12.5px;line-height:1.5}}
code{{font-family:ui-monospace,Consolas,monospace;font-size:.92em;background:#f2f4f7;padding:1px 4px;border-radius:4px;word-break:break-word}}
pre code{{background:transparent;padding:0;color:inherit}}
.twrap{{overflow-x:auto;margin:8px 0}}table{{border-collapse:collapse;width:100%;font-size:12.5px;min-width:480px}}
th,td{{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#f9fafb}}
.count{{font-size:12px;color:var(--sub);margin:8px 2px 0}}
.hidden{{display:none}}
.entry.extra{{display:none}}
#elist.showall .entry.extra{{display:block}}
.morebtn{{border:1px solid var(--line);background:var(--card);color:var(--brand);border-radius:8px;padding:6px 12px;font-size:12.5px;cursor:pointer;margin-left:8px}}
.foot{{margin-top:18px;padding:10px 13px;background:var(--card);border:1px solid var(--line);border-radius:10px;color:var(--sub);font-size:12px;line-height:1.65}}
</style>
</head>
<body>
<div class="wrap">
<header class="top">
  <h1>观企 · 谁做过什么</h1>
  <p>按时间倒序查每件事是谁做的、改到哪一步；搜公司名或关键词即可。</p>
  <p>最新：{esc(latest_dates)} ｜ 共 <b id="n-entry">{len(entries)}</b> 条 ｜ <a href="{GH_SITE_INDEX}">返回公司卡片首页</a> ｜ <a href="https://github.com/logic77lhl/china-quality-equity-research/tree/main/AI_HANDOFF" target="_blank" rel="noopener">GitHub 原文目录 ↗</a></p>
</header>
<div class="toolbar">
  <input id="q" type="search" placeholder="搜公司名、代码、AI 名称或关键词" oninput="filterAll()">
  <div class="nav">{"".join(nav_items)}<a class="home" href="#entries">做事记录</a></div>
  <div class="count" id="cnt"></div>
</div>
{"".join(doc_sections)}
<h2 class="sec" id="entries">做事记录（最新在前）<button class="morebtn" id="showall" onclick="showAll()">显示全部 {len(entries)} 条</button></h2>
<div id="elist">{"".join(entry_cards)}</div>
<div class="foot" id="disclaimer"><b>免责声明：</b>本页是项目协作与交接记录，不是投资分析页面，<b>不构成任何投资建议</b>、买卖推荐、目标价或收益预测。页面涉及的价格数据截至 {esc(price_as_of)}，财报期为 {esc(period)}；数据可能存在延迟、缺失或口径差异，请以交易所公告与公司定期报告原文为准。据此操作，风险自担。</div>
</div>
<script>
const ENTRY_COUNT = {len(entries)};
let userExpanded = false;
function showAll(){{
  userExpanded = !userExpanded;
  document.getElementById('elist').classList.toggle('showall', userExpanded);
  document.getElementById('showall').textContent = userExpanded ? '只看最近 3 条' : '显示全部 {len(entries)} 条';
  document.getElementById('cnt').textContent = userExpanded ? '已展开全部 ' + ENTRY_COUNT + ' 条' : '';
}}
function filterAll(){{
  const q = document.getElementById('q').value.trim().toLowerCase();
  const terms = q.split(/\\s+/).filter(Boolean);
  document.getElementById('elist').classList.toggle('showall', !!q || userExpanded);
  let shown = 0;
  document.querySelectorAll('.entry').forEach(el=>{{
    const s = el.getAttribute('data-search') || '';
    const ok = terms.every(t=>s.includes(t));
    el.classList.toggle('hidden', !ok);
    if(ok){{ shown++; if(q) el.querySelector('details').open = true; }}
  }});
  document.querySelectorAll('.doc-card').forEach(el=>{{
    const s = el.getAttribute('data-search') || '';
    el.classList.toggle('hidden', !(terms.every(t=>s.includes(t))));
  }});
  document.getElementById('cnt').textContent = q ? ('匹配 ' + shown + ' 条') : (userExpanded ? '已展开全部 ' + ENTRY_COUNT + ' 条' : '');
}}
</script>
</body>
</html>
"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(page, encoding="utf-8", newline="\n")
    print(f"AI handoff html written: {OUT_HTML} ({len(page.encode('utf-8'))} bytes, entries={len(entries)})")
    return OUT_HTML


if __name__ == "__main__":
    build()
