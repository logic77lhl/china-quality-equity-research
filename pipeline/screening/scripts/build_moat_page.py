#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观企 77 家护城河核查 · 渲染层（纯标准库）。

读 output/screening.json + config/moat.json（手写分析层）→ 写 本期交付/77家护城河核查.html
判断的是「结构」不是「景气」；不联网、不改口径。
"""
from __future__ import annotations

import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
D = json.load(io.open(str(ROOT / "output" / "screening.json"), encoding="utf-8"))
MOAT = json.load(io.open(str(ROOT / "config" / "moat.json"), encoding="utf-8"))
OUT = REPO / "本期交付" / "77家护城河核查.html"
SNAP = D["meta"]["snapshot_date"]

A = {x["code"]: x for x in D["markets"]["A"]["rows"]}
M = {x["code"]: x for x in MOAT["companies"]}

# 卡片交叉（178 家观企卡片池）
try:
    CC = json.load(io.open(str(REPO / "data" / "company_cards.json"), encoding="utf-8"))
    cards = CC if isinstance(CC, list) else CC.get("cards") or CC.get("companies") or []
    card_names = {c.get("name") or c.get("company") or "" for c in cards}
except Exception:
    card_names = set()


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


LV_CLS = {"强": "t-green", "中": "t-blue", "弱": "t-gray"}


def lv_tag(level, cyc):
    s = f'<span class="tag {LV_CLS[level]}">{level}</span>'
    if cyc:
        s += ' <span class="tag t-amber">周期</span>'
    return s


def type_txt(types):
    return "、".join(types) if types and types != ["无"] else "—"


rows = []
for x in sorted(A.values(), key=lambda r: -r["sc"]):
    m = M[x["code"]]
    card = "卡片" if x["name"] in card_names else "框架"
    basis = f'<span class="tag {"t-blue" if card == "卡片" else "t-gray"}">{card}</span>'
    tags = []
    if x.get("fin"):
        tags.append("金融")
    if "A+H" in (x.get("tags") or []):
        tags.append("A+H")
    if "北交所" in (x.get("tags") or []):
        tags.append("北交所")
    tg = " ".join(f'<span class="tag t-gray">{esc(t)}</span>' for t in tags)
    rows.append(
        f'<tr><td class="n tiny">{rows.__len__() + 1}</td>'
        f'<td><span class="nm">{esc(x["name"])}</span><span class="code">{esc(x["code"])}</span> {tg}</td>'
        f'<td class="n"><b>{x["sc"]:.1f}</b></td>'
        f'<td class="c tiny">{esc(x["ind"])}</td>'
        f'<td class="c">{lv_tag(m["level"], m["cyc"])}</td>'
        f'<td class="c tiny">{esc(type_txt(m["types"]))}</td>'
        f'<td>{esc(m["note"])}</td>'
        f'<td class="tiny" style="color:var(--amber)">{esc(m["risk"])}</td>'
        f'<td class="c tiny">{basis}</td></tr>')
full_tbl = (
    '<div class="tablebox"><table><thead><tr><th class="c">#</th><th>公司</th><th class="n">评分</th>'
    '<th class="c">行业</th><th class="c">强度</th><th class="c">来源</th><th>一句话判断（结构，非景气）</th>'
    '<th>主要风险</th><th class="c">依据</th></tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>')

# 分组
strong = [c for c in MOAT["companies"] if c["level"] == "强"]
strong_nc = [c for c in strong if not c["cyc"]]
strong_c = [c for c in strong if c["cyc"]]
mid = [c for c in MOAT["companies"] if c["level"] == "中"]
weak = [c for c in MOAT["companies"] if c["level"] == "弱"]
cyc_all = [c for c in MOAT["companies"] if c["cyc"]]
cyc_top = [c for c in cyc_all if A[c["code"]]["sc"] >= 55]

n_card = sum(1 for x in A.values() if x["name"] in card_names)


def group_tbl(lst, with_note=True):
    r = []
    for c in sorted(lst, key=lambda z: -A[z["code"]]["sc"]):
        x = A[c["code"]]
        nm = x["name"] + ("（原东亚机械）" if c["code"] == "301028" else "")
        r.append(
            f'<tr><td><span class="nm">{esc(nm)}</span><span class="code">{esc(c["code"])}</span></td>'
            f'<td class="n"><b>{x["sc"]:.1f}</b></td>'
            f'<td class="n">{x["pe"]:.1f}</td><td class="n">{x["divy"]:.1f}%</td>'
            f'<td class="c">{lv_tag(c["level"], c["cyc"])}</td>'
            f'<td class="c tiny">{esc(type_txt(c["types"]))}</td>'
            + (f'<td>{esc(c["note"])}</td><td class="tiny" style="color:var(--amber)">{esc(c["risk"])}</td>' if with_note else "")
            + '</tr>')
    head = ('<thead><tr><th>公司</th><th class="n">评分</th><th class="n">PE</th><th class="n">股息率</th>'
            '<th class="c">强度</th><th class="c">来源</th>'
            + ('<th>判断</th><th>主要风险</th>' if with_note else '') + '</tr></thead>')
    return f'<div class="tablebox dense"><table>{head}<tbody>' + "".join(r) + '</tbody></table></div>'


strong_tbl = group_tbl(strong)
cyc_tbl = group_tbl(cyc_top)
weak_tbl = group_tbl(weak, with_note=False)
mid_tbl = group_tbl(mid, with_note=False)

L1 = "、".join(f'{A[c["code"]]["name"]}' for c in sorted(strong_nc, key=lambda z: -A[z["code"]]["sc"]))
L2 = "、".join(f'{A[c["code"]]["name"]}' for c in sorted(strong_c, key=lambda z: -A[z["code"]]["sc"]))

CSS = """
:root{--bg:#F6F5F2;--card:#FFFFFF;--ink:#2A2924;--muted:#5A5548;--line:#DED9CA;--line-soft:#ECE8DF;--blue:#5266EB;--soft:#ECEEFF;--green:#2F7D57;--greenbg:#E7F2EC;--amber:#A9762B;--amberbg:#F8EFE0;--red:#B54A3A;--redbg:#F8E9E5;--graybg:#EFEBE1;--num:ui-monospace,"SFMono-Regular","Cascadia Mono",Consolas,monospace;--serif:Georgia,"Songti SC","Noto Serif SC","SimSun",serif}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.7 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:26px 16px 70px}
a{color:var(--blue);text-decoration:none}
a:hover{text-decoration:underline}
.brand{color:var(--blue);font-size:11px;letter-spacing:.18em;font-weight:600}
h1{margin:4px 0 4px;font-size:29px;font-weight:600;font-family:var(--serif);letter-spacing:.01em}
h2{margin:34px 0 8px;font-size:19px;font-weight:600;font-family:var(--serif);padding-bottom:6px;border-bottom:1px solid var(--line)}
h3{margin:20px 0 6px;font-size:14.5px;font-weight:600}
.sub{color:var(--muted);font-size:12.5px}
.topnav{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:10px 0 14px;font-size:12.5px}
.topnav a{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:5px 12px}
.topnav a:hover{border-color:var(--blue);text-decoration:none}
.lead{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:12px 0 4px}
.lead p{margin:5px 0}
.lead .em{color:var(--blue);font-weight:600}
.note{color:var(--muted);font-size:12.5px}
.cards{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0 4px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;min-width:150px;flex:1 1 160px}
.kpi b{display:block;font-family:var(--num);font-size:24px;font-weight:600;line-height:1.25}
.kpi span{color:var(--muted);font-size:11.5px;display:block;margin-top:2px}
.kpi .u{font-size:12px;color:var(--muted);font-family:inherit;margin-left:2px}
.box{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 16px;margin:10px 0}
.tablebox{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow-x:auto;margin:8px 0 12px}
.dense table{font-size:12.5px}
.dense th,.dense td{padding:5px 8px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:7px 10px;border-bottom:1px solid var(--line-soft);text-align:left;white-space:nowrap}
th{background:#FBF9F6;color:var(--muted);font-weight:500;font-size:11.5px;letter-spacing:.03em;vertical-align:bottom}
tbody tr:hover{background:#FBF9F6}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;font-family:var(--num)}
td.c,th.c{text-align:center}
.nm{font-weight:600}
.code{color:var(--muted);font-size:11px;margin-left:5px;font-family:var(--num)}
.tag{display:inline-block;padding:1px 7px;border-radius:999px;font-size:11px;font-weight:500;white-space:nowrap}
.t-green{background:var(--greenbg);color:var(--green)}
.t-amber{background:var(--amberbg);color:var(--amber)}
.t-blue{background:var(--soft);color:var(--blue)}
.t-gray{background:var(--graybg);color:var(--muted)}
.tiny{font-size:11.5px;color:var(--muted)}
.foot{margin-top:26px;padding-top:12px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
ul.tight{margin:6px 0 10px;padding-left:20px}
ul.tight li{margin:4px 0}
"""

P = []
P.append('<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">\n'
         '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n')
P.append('<title>观企 · 77 家护城河核查：读完年报，还剩谁</title>\n<style>' + CSS + '</style>\n</head>\n<body>\n<div class="wrap">\n')

P.append(f'''<div class="brand">观企 · GUANQI</div>
<h1>77 家护城河核查：读完年报，还剩谁</h1>
<div class="sub">A 股初筛名单逐家结构判断 ｜ 数据快照 {SNAP} ｜ 判断的是「结构」，不是「景气」｜ 研究名录，不构成投资建议、不含目标价</div>
<div class="topnav">
  <a href="../index.html">← 返回公司卡片目录</a>
  <a href="全市场初筛-三市场与历史窗口.html">← 全市场初筛（名单与 22 年窗口）</a>
  <a href="#g1">① 强护城河</a><a href="#g2">② 周期警示</a><a href="#g3">③ 中等</a><a href="#g4">④ 弱</a><a href="#all">⑤ 77 家全表</a><a href="#layer">⑥ 读完年报后的分层</a><a href="#edge">⑦ 方法与边界</a>
</div>

<div class="lead">
<p>初筛的量化门槛回答的是「<b>先读谁的年报</b>」；这一页做第二步：对 77 家逐家判断<b>结构壁垒</b>——把「ROE 五年都高」拆成「高是因为生意里有别人拿不走的东西」，还是「高只是因为这五年周期站在它这边」。结论不是改名单，是给名单<b>分层</b>。</p>
<p><b>一句话答案：</b>77 家里，<b>{len(strong)} 家</b>有难以复制的结构壁垒（其中 {len(strong_c)} 家盈利带周期属性），<b>{len(mid)} 家</b>有真实但可侵蚀的壁垒，<b>{len(weak)} 家</b>主要靠规模、成本或周期位置——量化过线 ≠ 结构过硬。</p>
<p class="note" style="margin-bottom:0">方法：五类来源（品牌 / 批文资质 / 转换成本 / 成本优势 / 有效规模，资源归入成本-资源）；<b>强</b> = 壁垒难以复制，<b>中</b> = 有真实壁垒但可被侵蚀或依赖单一要素，<b>弱</b> = 缺结构性壁垒；「周期」标记 = 盈利本身随商品/价格周期大幅波动。{n_card} 家有仓库卡片证据可交叉核对，其余为框架判断。本页为分析判断，非实地尽调。</p>
</div>

<h2 id="g1">① 强护城河：{len(strong)} 家（量化过线 + 结构过硬）</h2>
{strong_tbl}
<p class="note">读法：这一组是「先读年报」变成「读完年报还在」的第一梯队。注意三家带周期标记的（陕煤、宝丰、福耀）：壁垒是真实的成本/资源优势，但盈利跟着煤价、烯烃价、车市走——壁垒强 ≠ 每年都赚这么多。</p>

<h2 id="g2">② 周期警示：评分踩在周期上（评分 ≥55 且带周期标记，共 {len(cyc_top)} 家 / 全名单周期标记 {len(cyc_all)} 家）</h2>
{cyc_tbl}
<p class="note">读法：A 股评分前十里有神火股份、中谷物流、紫金矿业三家周期公司——它们的 ROE 五年都 ≥12% 是因为 2021–2025 商品景气整体站在它们这边，不是因为生意里有壁垒。22 年历史归因里「出榜一半是 ROE 下滑（52%）」主要就是这一类：量化评分对它们是<b>后视镜</b>，用它们前先自己判断周期位置。</p>

<h2 id="g3">③ 中等壁垒：{len(mid)} 家（有真实壁垒，但可被侵蚀或依赖单一要素）</h2>
{mid_tbl}
<p class="note">读法：这一组的判断落点在「壁垒还能守住多久」——银行的区域与负债成本、消费品的品牌老化速度、代工与渠道型公司的可替代性。它们的低估值和高股息是补偿，不是护城河本身。</p>

<h2 id="g4">④ 弱护城河：{len(weak)} 家（量化过线、结构最弱）</h2>
{weak_tbl}
<p class="note">读法：这一组主要是三种情况——纯规模/成本（苏美达、工业富联、凌霄泵业）、同质化行业里的低估值（兴业/上海/苏州等银行、瑞达期货）、靠单一产品或老字号（奇正藏药、广州酒家、海澜之家）。它们在榜靠的是「便宜 + 愿意分」，不是「拿不走」。22 年数据显示 62% 的上榜公司只路过一两年——最像的正是这一组。</p>

<h2 id="all">⑤ 77 家全表（按评分降序）</h2>
{full_tbl}

<h2 id="layer">⑥ 读完年报后的分层</h2>
<div class="box">
<ul class="tight">
<li><b>第一层 · 结构壁垒 + 便宜分红（{len(strong_nc)} 家）：</b>{L1}——壁垒与估值、分红同时成立，是「先读谁的年报」的直接答案。</li>
<li><b>第二层 · 壁垒真实但盈利有周期（{len(strong_c)} 家）：</b>{L2}——结构过硬，盈利跟着价格周期走；判断它们要先判断周期位置。</li>
<li><b>第三层 · 中等壁垒（{len(mid)} 家）：</b>以低估值 + 高股息补偿壁垒的可侵蚀性；银行占大头，逐家看负债成本与资产质量的边际变化。</li>
<li><b>第四层 · 弱壁垒（{len(weak)} 家）：</b>量化过线但缺结构性壁垒——把它们当「周期与估值的机会清单」而非长期持有候选。</li>
</ul>
<p class="note" style="margin-bottom:0">口径提醒：量化评分（0–100）来自同一市场名单内的相对百分位，本页分层不改变评分与名单本身。</p>
</div>

<h2 id="edge">⑦ 方法与边界</h2>
<div class="box">
<ul class="tight">
<li><b>判断对象是「结构」：</b>壁垒能否被复制、盈利是否依赖周期位置；不预测景气，不判断涨跌。</li>
<li><b>证据分层：</b>{n_card} 家有仓库卡片（178 家观企池）可交叉核对；其余 35 家为行业结构框架判断，信息源为公开商业模式，<b>非实地尽调</b>。</li>
<li><b>与量化层的关系：</b>护城河判断写在 <code>pipeline/screening/config/moat.json</code>（手写源文件），量化名单由 <code>screen.py</code> 独立计算，两层互不污染——改判断不改数字，改数字不改判断。</li>
<li><b>已知边界：</b>金融专项指标（不良率/拨备/EV）缺失，银行的判断主要看区域与负债结构；中小盘（北交所 5 家）信息披露薄，判断置信度低于大盘。</li>
<li><b>红线：</b>本页是研究名录与判断分层，不含目标价、买卖建议或收益预测。</li>
</ul>
</div>

<div class="foot">观企 · GUANQI ｜ 77 家护城河核查 ｜ 数据快照 {SNAP} ｜ 与《全市场初筛》《样板案例复盘》配套使用 ｜ 复现：<code>python pipeline/screening/scripts/run.py --offline</code></div>
''')

P.append('</div>\n</body>\n</html>\n')
html = "\n".join(P)
io.open(OUT, "w", encoding="utf-8", newline="\n").write(html)
print(f"written {len(html)} chars -> {OUT}")
print(f"强 {len(strong)}（非周期 {len(strong_nc)}）中 {len(mid)} 弱 {len(weak)} 周期标记 {len(cyc_all)} 卡片交叉 {n_card}")
