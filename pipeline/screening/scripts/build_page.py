#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观企全市场初筛 · 渲染层（纯标准库）。

读 output/screening.json → 写 本期交付/全市场初筛-三市场与历史窗口.html
不联网、不算口径；口径在 config/rules.json + scripts/screen.py。
"""
from __future__ import annotations

import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
D = json.load(io.open(str(ROOT / "output" / "screening.json"), encoding="utf-8"))
OUT = REPO / "本期交付" / "全市场初筛-三市场与历史窗口.html"

META = D["meta"]
MK = D["markets"]
A_S, HK_S, US_S = MK["A"]["rows"], MK["HK"]["rows"], MK["US"]["rows"]
TOT = D["totals"]
HIST = D["history"]
HS = HIST["stats"]
ATT = D.get("attribution") or {}
CONCL = D.get("conclusions") or []
SNAP = META["snapshot_date"]
YEARS = [y["t"] for y in HIST["years"]]


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tier_cls(sc):
    return "hi" if sc >= 70 else ("lo" if sc < 45 else "")


def score_table(market, items):
    rows = []
    for i, x in enumerate(items, 1):
        tg_html = " ".join(f'<span class="tag t-gray">{esc(t)}</span>' for t in x["tags"]) or '<span class="tiny">—</span>'
        cy = "—" if x["cy"] is None or x["fin"] else f'{x["cy"]:.2f}'
        g = "—" if x["growth"] is None else f'{x["growth"]:.1f}%'
        q = f'{x["roe_avg"]:.1f}' + ('<span class="tiny">*</span>' if x["roe_avg"] > 100 else "")
        payout = "—" if x["payout"] is None else f'{x["payout"]:.0f}%'
        dm = x["dims"]
        rows.append(
            f'<tr><td class="n tiny">{i}</td>'
            f'<td><span class="nm">{esc(x["name"])}</span><span class="code">{esc(x["code"])}</span></td>'
            f'<td class="n"><b class="{tier_cls(x["sc"])}">{x["sc"]:.1f}</b></td>'
            f'<td class="n">{dm["q"]}</td><td class="n">{dm["v"]}</td><td class="n">{dm["r"]}</td>'
            f'<td class="n">{dm["g"]}</td><td class="n">{dm["h"]}</td>'
            f'<td class="n">{q}</td><td class="n">{x["pe"]:.1f}</td><td class="n">{x["divy"]:.1f}%</td>'
            f'<td class="n">{payout}</td><td class="n">{cy}</td><td class="n">{g}</td>'
            f'<td>{tg_html}</td></tr>')
    head1 = ('<thead><tr>'
             '<th class="c" rowspan="2">#</th><th rowspan="2">公司</th><th class="n" rowspan="2">评分</th>'
             '<th class="c" colspan="5">五维（0–100）</th>'
             '<th class="n" rowspan="2">ROE<br>5年均</th><th class="n" rowspan="2">PE</th>'
             '<th class="n" rowspan="2">股息率</th><th class="n" rowspan="2">5年<br>分红率</th>'
             '<th class="n" rowspan="2">净现比</th><th class="n" rowspan="2">季报<br>同比</th>'
             '<th rowspan="2">标签</th></tr>'
             '<tr><th class="n" title="质量 40%">质量</th><th class="n" title="估值 25%">估值</th>'
             '<th class="n" title="股东回报 15%">回报</th><th class="n" title="成长 10%">成长</th>'
             '<th class="n" title="经营健康 10%">健康</th></tr></thead>')
    return f'<div class="tablebox dense"><table>{head1}<tbody>{"".join(rows)}</tbody></table></div>'


# ---------- 漏斗 ----------
FUN = D["funnel"]
fun_rows = "".join(
    f'<tr><td>{esc(r[0])}</td>' + "".join(
        f'<td class="n">{"—" if v == 0 else f"{v:,}" if isinstance(v, int) else v}</td>' for v in r[1:]) + "</tr>"
    for r in FUN["rows"])
fun_tbl = (
    '<div class="tablebox dense"><table><thead><tr><th>关卡</th>' +
    "".join(f'<th class="n">{esc(c[0])}<br><span class="tiny">{esc(c[1])}</span></th>' for c in FUN["cols"]) +
    '</tr></thead><tbody>' + fun_rows + '</tbody></table></div>'
)

# ---------- 滚动窗口 ----------
year_rows, persist_max = [], max((y["n"] for y in HIST["years"]), default=1)
maxcnt = max(1, persist_max)
for y in HIST["years"]:
    t = y["t"]
    bar = int(y["n"] / maxcnt * 100)
    p5 = f'{y["persist5"]}%' if y.get("persist5") is not None else "—"
    if y["n"] == 0:
        rep = "空榜：16 家过质量关，时点 PE 最低 22.1"
    elif y["new_names"]:
        rep = "、".join(y["new_names"][:3])
    else:
        rep = "—"
    year_rows.append(
        f'<tr><td><b>{t}</b> <span class="tiny">{y["window"]}</span></td>'
        f'<td class="n"><span style="display:inline-block;height:8px;width:{bar}%;min-width:2px;background:var(--blue);'
        f'opacity:.75;border-radius:2px;vertical-align:middle;margin-right:6px"></span><b>{y["n"]}</b></td>'
        f'<td class="n">{y["entries"]}</td><td class="n">{y["exits"]}</td><td class="n">{y["keep"]}</td>'
        f'<td class="n">{p5}</td><td class="tiny">{esc(rep)}</td></tr>')
year_tbl = (
    '<div class="tablebox"><table><thead><tr><th>年份（窗口）</th><th class="n">在榜</th><th class="n">新进</th>'
    '<th class="n">退出</th><th class="n">上年留到今年</th><th class="n">5 年后还在</th><th>新进代表（按当年 ROE）</th>'
    '</tr></thead><tbody>' + "".join(year_rows) + '</tbody></table></div>'
)

streaks7 = [s for s in HIST["streaks"] if s["n"] >= 7]
streak_rows = []
for x in streaks7:
    tag = '<span class="tag t-green">在</span>' if x["in_live"] else '<span class="tag t-gray">已出</span>'
    streak_rows.append(
        f'<tr><td><span class="nm">{esc(x["name"])}</span><span class="code">{esc(x["code"])}</span></td>'
        f'<td class="n"><b>{x["n"]}</b> 年</td><td class="c">{x["start"]}–{x["end"]}</td>'
        f'<td class="c">{"金融" if x["fin"] else "—"}</td>'
        f'<td class="n">{x["pe"]:.1f}</td><td class="n">{x["divy"]:.1f}%</td><td class="c">{tag}</td></tr>')
streak_tbl = (
    '<div class="tablebox dense"><table><thead><tr><th>公司</th><th class="n">连续在榜</th><th class="c">起止</th>'
    '<th class="c">类型</th><th class="n">最后在榜那年 PE</th><th class="n">当年股息率</th><th class="c">现行名单</th>'
    '</tr></thead><tbody>' + "".join(streak_rows) + '</tbody></table></div>'
)
n_streak7_fin = sum(1 for x in streaks7 if x["fin"])

ever_rows = []
for x in HIST["ever"]:
    tag = '<span class="tag t-green">在</span>' if x["in_live"] else '<span class="tag t-gray">已出</span>'
    ever_rows.append(
        f'<tr><td><span class="nm">{esc(x["name"])}</span><span class="code">{esc(x["code"])}</span></td>'
        f'<td class="c">{x["first"]}</td><td class="c">{x["last"]}</td>'
        f'<td class="n">{x["longest"]}</td><td class="n">{x["total"]}</td>'
        f'<td class="c">{"金融" if x["fin"] else "—"}</td><td class="c">{tag}</td></tr>')
ever_tbl = (
    '<div class="tablebox dense"><table><thead><tr><th>公司</th><th class="c">首次入榜</th><th class="c">最后在榜</th>'
    '<th class="n">最长连续</th><th class="n">累计在榜</th><th class="c">类型</th><th class="c">现行名单</th>'
    '</tr></thead><tbody>' + "".join(ever_rows) + '</tbody></table></div>'
)
tdist = HS["tenure_dist"]
tdist_txt = "、".join(f"{k} 年 {tdist[k]} 家" for k in ("1", "2", "3–5", "6–9", "10+") if k in tdist)

# 出榜归因表
ATT_ORDER = ["盈利下滑 (ROE)", "估值变贵 (PE/股息率)", "现金流转弱 (净现比)", "分红率下降", "分红中断/减少", "数据缺失/退市", "其他"]
att_rows = []
for k in ATT_ORDER:
    v = (ATT.get("by_main") or {}).get(k)
    if not v:
        continue
    p = round(v / ATT["events"] * 100) if ATT.get("events") else 0
    bar = int(p * 2.2)
    att_rows.append(
        f'<tr><td>{esc(k)}</td><td class="n">{v}</td><td class="n">{p}%</td>'
        f'<td><span style="display:inline-block;height:8px;width:{bar}%;min-width:2px;background:var(--blue);'
        f'opacity:.75;border-radius:2px;"></span></td></tr>')
att_tbl = (
    '<div class="tablebox"><table><thead><tr><th>退出主因（T 年在榜、T+1 年出榜）</th><th class="n">次数</th>'
    '<th class="n">占比</th><th style="width:45%"></th></tr></thead><tbody>' + "".join(att_rows) + '</tbody></table></div>'
    if att_rows else "")

hk_anchor = D.get("hk_anchor", {})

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
.t-red{background:var(--redbg);color:var(--red)}
.t-amber{background:var(--amberbg);color:var(--amber)}
.t-blue{background:var(--soft);color:var(--blue)}
.t-gray{background:var(--graybg);color:var(--muted)}
.tiny{font-size:11.5px;color:var(--muted)}
b.hi{color:var(--blue)}
b.lo{color:var(--muted);font-weight:500}
ul.tight{margin:6px 0 10px;padding-left:20px}
ul.tight li{margin:4px 0}
details.win{margin:8px 0 10px;border:1px solid var(--line);border-radius:10px;background:var(--card);overflow:hidden}
details.win summary{cursor:pointer;padding:9px 14px;font-weight:600;font-size:13.5px;background:#FBF9F6}
details.plain{margin:8px 0;border:1px solid var(--line);border-radius:10px;background:var(--card);overflow:hidden}
details.plain summary{cursor:pointer;padding:10px 14px;font-weight:600;font-size:14px;background:#FBF9F6}
details.plain .box{border:0;margin:0;border-radius:0;border-top:1px solid var(--line)}
.foot{margin-top:26px;padding-top:12px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
@media(max-width:640px){h1{font-size:22px}.kpi{min-width:120px}}
"""

P = []
P.append('<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">\n'
         '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n')
P.append('<title>观企 · 全市场初筛：一把尺子，三个市场，22 年</title>\n<style>' + CSS + '</style>\n</head>\n<body>\n<div class="wrap">\n')

# 顶部
SRC_LINK = {"② 漏斗": "#funnel", "③ 逐年表": "#history", "③ 出榜归因": "#att",
            "③ 连续在榜": "#streak", "③ 全部 243 家": "#ever"}
concl_rows = "".join(
    f'<tr><td><b>{esc(c["k"])}</b></td><td class="n"><b class="hi">{esc(c["v"])}</b></td>'
    f'<td>{esc(c["ev"])}</td><td class="c"><a href="{SRC_LINK.get(c["src"], "#history")}">{esc(c["src"])}</a></td></tr>'
    for c in CONCL)
concl_tbl = ('<div class="tablebox"><table><thead><tr><th>项目</th><th class="n">数字</th><th>依据</th>'
             '<th class="c">出处</th></tr></thead><tbody>' + concl_rows + '</tbody></table></div>')
P.append(f'''<div class="brand">观企 · GUANQI</div>
<h1>全市场初筛：A 股 {MK["A"]["n"]} · 港股 {MK["HK"]["n"]} · 美股 {MK["US"]["n"]} · 22 年滚动窗口</h1>
<div class="sub">数据快照 {SNAP} ｜ 口径 <code>pipeline/screening/config/rules.json</code> ｜ 每年 5 月年报出齐后自动更新 ｜ 研究名录，不构成投资建议</div>
<div class="topnav">
  <a href="../index.html">← 返回公司卡片目录</a>
  <a href="样板案例-可口可乐与苹果.html">样板案例复盘（13 例）</a>
  <a href="#concl">⓪ 结论</a><a href="#list">① 名单</a><a href="#funnel">② 漏斗</a><a href="#history">③ 滚动窗口</a><a href="#rule">④ 口径与边界</a>
</div>

<h2 id="concl">⓪ 结论</h2>
{concl_tbl}
''')

# ① 名单
P.append(f'''
<h2 id="list">① 名单（按初筛评分从高到低）</h2>
<div class="cards">
<div class="kpi"><b>{MK["A"]["n"]}<span class="u">家</span></b><span>A 股：非金融 {MK["A"]["nonfin"]} + 金融 {MK["A"]["fin"]}（样本 {MK["A"]["sample"]:,}）</span></div>
<div class="kpi"><b>{MK["HK"]["n"]}<span class="u">家</span></b><span>港股：非金融 {MK["HK"]["nonfin"]} + 金融 {MK["HK"]["fin"]}（样本 {MK["HK"]["sample"]}）</span></div>
<div class="kpi"><b>{MK["US"]["n"]}<span class="u">家</span></b><span>美股（基础样本 {MK["US"]["sample"]:,}，只含美元报表）</span></div>
<div class="kpi"><b>{TOT["uniq"]}<span class="u">家</span></b><span>去重后合计（{TOT["codes"]} 家次，A/H 重复 {TOT["dup"]} 家）</span></div>
</div>
<div class="tablebox dense"><table><thead><tr><th>评分维度</th><th class="n">权重</th><th>子项（同一市场名单内百分位，0–100）</th></tr></thead><tbody>
<tr><td>质量</td><td class="n">40%</td><td>ROE 五年均值 50% ＋ ROE 五年最低 50%（ROE &gt;100% 按 100% 计）</td></tr>
<tr><td>估值</td><td class="n">25%</td><td>100 − PE 百分位</td></tr>
<tr><td>股东回报</td><td class="n">15%</td><td>五年均分红率 50% ＋ 股息率 50%（分红率 &gt;100% 封顶 50 分）</td></tr>
<tr><td>成长</td><td class="n">10%</td><td>最新季报归母同比（缺失按 50）</td></tr>
<tr><td>经营健康</td><td class="n">10%</td><td>五年净现比（金融不适用，按 50）</td></tr>
</tbody></table></div>
<p class="note">评分只用于本页排序；不是首页复核分，不是买卖信号。</p>

<h3 id="a-list">A 股 · {MK["A"]["n"]} 家（非金融 {MK["A"]["nonfin"]} + 金融 {MK["A"]["fin"]}）</h3>
{score_table("A", A_S)}
<p class="note">年报 {META["latest_annual_year"] - 4}–{META["latest_annual_year"]} ＋ {META["latest_quarter"]} 季报 ＋ 现价；金融 {MK["A"]["fin"]} 家走变体（ROE 均 ≥10%、无净现比、分红率 ≥25%、PE ≤10、季报 ≥−30%）。</p>

<h3>港股 · {MK["HK"]["n"]} 家（非金融 {MK["HK"]["nonfin"]} + 金融 {MK["HK"]["fin"]}）</h3>
{score_table("HK", HK_S)}
<p class="note">样本 {MK["HK"]["sample"]} = 五年年报齐全 ＋ 市值 ≥50 亿港元（非全市场）；PE/PB 按市值反推现价重算；金融另加 PB ≤1.5、PE ≤15、股息率 ≥3%；沪上阿姨 2025-05 上市，ROE 含上市前年份。</p>

<h4>港股龙头与中概股：卡在哪一关（2027-01 手工核对）</h4>
<table>
<thead><tr><th>公司</th><th>五年指标</th><th>卡在哪一关</th></tr></thead>
<tbody>
<tr><td>网易-S 09999</td><td>ROE 均 22.0 / 低 19.0、派 54%、股息率 2.6%、PE 14.9</td><td>—（评分 46.1，名单内唯一中概）</td></tr>
<tr><td>腾讯控股 00700</td><td>ROE 均 22.5 / 低 15.1、净现比 1.17、PE 11.7</td><td>分红关：派息率 25.3% &lt; 30%、股息率 1.5% &lt; 2%（回购不计入 v1.3 口径）</td></tr>
<tr><td>港交所 00388</td><td>ROE 均 25.1 / 低 20.3、派 140%、股息率 4.0%</td><td>估值关：PE 22.6 &gt; 20</td></tr>
<tr><td>汇丰控股 00005</td><td>ROE 均 10.0 / 低 6.4</td><td>质量关：ROE 低 6.4% &lt; 12%</td></tr>
<tr><td>友邦保险 01299</td><td>ROE 低 0.6（2022 IFRS17）</td><td>质量关：ROE 低 &lt; 12%</td></tr>
<tr><td>阿里巴巴-W 09988</td><td>库内无年报行（3 月年结）；手工核 ROE 低 6.7、股息率 1.2%、派 40%</td><td>未进样本（财年错位）；补齐后质量关 ＋ 分红关</td></tr>
<tr><td>京东集团-SW 09618</td><td>2021 ROE −1.8；ROE 均 8.0；2025 派 50%</td><td>前置剔除（五年全盈利）＋ 质量关</td></tr>
<tr><td>美团-W 03690 / 小米集团-W 01810 / 理想汽车-W 02015</td><td>美团 2025 ROE −14.4；小米低 1.8；理想低 −4.7</td><td>质量关 ＋ 分红关（三家未分红）</td></tr>
</tbody>
</table>
<p class="note">美股侧中概 ADR（拼多多 / 百度 / 腾讯音乐 / 中通 / 富途）为本币报表，被美元报表过滤排除（本币「股息支付」÷ 美元市值虚高 6–7 倍）；按 2025 财年口径亦不过：拼多多、百度未分红，阿里派 18.9% &lt; 30%，腾讯音乐 ROE 均 9.7% &lt; 15%，中通 ROE 低 9.7% &lt; 12%，富途派 8% &lt; 30%。纳入中概需「回购视同分红」口径变体，属规则变更。</p>

<h3>美股 · {MK["US"]["n"]} 家（只含美元报表；百富门 A/B 双类股只列 A）</h3>
{score_table("US", US_S)}
<p class="note">基础样本 {MK["US"]["sample"]:,}（五年 EPS 全正、有行情、美元报表）；金融仅 {MK["US"]["fin"]} 家通过（大银行指标东财缺）。标签：MLP = 合伙制（分红含少数股东分配）；ROE&gt;100% = 回购致负净资产；&lt;10亿$ = 小盘；分红率&gt;100% = 超额派息。</p>
''')

# ② 漏斗
P.append(f'''
<h2 id="funnel">② 漏斗：每一关还剩多少</h2>
{fun_tbl}
<p class="note">每列 = 过完该关后剩余家数。美股末行 49 − 百富门 B 类股（与 A 类同公司只留 A）= {MK["US"]["n"]}。</p>
''')

# ③ 滚动窗口
empty_txt = "、".join(str(y) for y in HS["empty_years"]) if HS["empty_years"] else "—"
P.append(f'''
<h2 id="history">③ 滚动五年窗口：每年一榜（{YEARS[0]}–{YEARS[-1]}，{HS["n_windows"]} 榜），{HS["n_ever"]} 家上过榜</h2>
<div class="cards">
<div class="kpi"><b>{HS["n_windows"]}<span class="u">榜</span></b><span>窗口 5 年、每年滑 1 格（{YEARS[0] - 4}–{YEARS[0]} → {YEARS[-1] - 4}–{YEARS[-1]}）</span></div>
<div class="kpi"><b>{HS["n_ever"]}<span class="u">家</span></b><span>历史上过榜（去重）；4 个切块窗口只看见 {HS["old_hist"]} 家</span></div>
<div class="kpi"><b>{HS["max_run"]}<span class="u">年</span></b><span>最长连续在榜：{'、'.join(HS["max_run_names"])}（2010–{YEARS[-1]}）</span></div>
<div class="kpi"><b>{HS["avg_persist"]}<span class="u">%</span></b><span>入榜 5 年后仍在榜（各年平均）</span></div>
<div class="kpi"><b>{HS["n_still"]}<span class="u">家</span></b><span>现行名单 {HS["n_live"]} 家里曾在滚动榜上的（另 {HS["n_live_new"]} 家是今年才进来的）</span></div>
</div>
<div class="tablebox dense"><table><thead><tr><th>窗口口径</th><th>值</th></tr></thead><tbody>
<tr><td>第 T 年一榜</td><td>T−4…T 五年年报 ＋ T 年 12-31 不复权收盘价；T = {YEARS[0]}…{YEARS[-1]}，每年滑 1 格，共 {HS["n_windows"]} 榜</td></tr>
<tr><td>门槛</td><td>与现行同一套（金融走变体）；不叠加最新季报；2021 年起并入中期分红</td></tr>
<tr><td>年末价</td><td>1,546 条，缺 11 条（双汇发展 2006、招商港口 2006–2008 / 2010–2013、航天信息 2015、国海证券 2016、越秀资本 2016）——缺价候选不参与对应年份</td></tr>
<tr><td>切块对比</td><td>2000–2019 段：四个不重叠窗口 {HS["old_hist"]} 家 vs 滚动 {HS["roll16"]} 家（{HS["cut_pct"]}% 只在窗口中间年份通过）</td></tr>
<tr><td>在榜年数分布</td><td>{tdist_txt}</td></tr>
</tbody></table></div>
{year_tbl}
<h3 id="att">为什么出榜：{ATT.get("events", "—")} 次退出事件的主因</h3>
{att_tbl}
<p class="note">{esc(ATT.get("note", ""))}</p>

<h3 id="streak">谁一直在榜（连续在榜 ≥ 7 年，共 {len(streaks7)} 段）</h3>
{streak_tbl}
<details class="plain" id="ever"><summary>全部 {HS["n_ever"]} 家上过榜的公司（首次入榜 / 最后在榜 / 最长连续 / 累计在榜 / 现行是否在内）</summary>
{ever_tbl}
</details>

<div class="tablebox dense"><table><thead><tr><th>历史锚点</th><th>结果</th></tr></thead><tbody>
<tr><td>港股 2019-12-31 单年粗锚（ROE ≥12% / PE ≤20 / 股息率 ≥2%）</td><td>{hk_anchor.get("n", "—")} 只 → 与现行 {MK["HK"]["n"]} 家重合 <b>{len(hk_anchor.get("overlap", []))} 家</b>（{"、".join(hk_anchor.get("overlap", []))}）</td></tr>
<tr><td>美股历史锚点</td><td>无：iFinD 历史年度条件返回 0，东财美股 F10 只留最新重述值，拿不到时点 PE 与股息率</td></tr>
</tbody></table></div>
''')

# ④ 口径与边界
P.append(f'''
<h2 id="rule">④ 口径与边界</h2>
<details class="plain"><summary>门槛怎么定（两类公司，同一漏斗）</summary>
<div class="box">
<p style="margin-top:0"><b>非金融（五个市场同一套）：</b>五年每年 ROE ≥ 12% 且五年均值 ≥ 15% → 五年累计净现比 ≥ 0.8 → 连续 5 年分红 → 五年平均分红率 ≥ 30% → 时点 PE ≤ 20 且股息率 ≥ 2% → 最新季报归母同比 ≥ −15%（历史窗口无此票）。</p>
<p><b>金融（银行 / 保险 / 证券 / 多元金融，同一漏斗变体）：</b>五年均 ROE ≥ 10% → 去掉净现比 → 连续 5 年分红 → 五年平均分红率 ≥ 25% → PE ≤ 10 且股息率 ≥ 2% → 最新季报同比 ≥ −30%。港股金融另加 PB ≤ 1.5、PE ≤ 15、股息率 ≥ 3%；港股非金融加 ROE ≤ 100%、分红率 ≤ 120% 的上限。</p>
<p class="note" style="margin-bottom:0">A 股金融 118 家通过 {MK["A"]["fin"]} 家（{MK["A"]["fin"] / 118 * 100:.0f}%）；非金融 5,108 家通过 {MK["A"]["nonfin"]} 家（{MK["A"]["nonfin"] / 5108 * 100:.1f}%）；通过率 {MK["A"]["fin"] / 118 / (MK["A"]["nonfin"] / 5108):.0f} 倍。</p>
</div></details>

<details class="plain"><summary>样本边界：三个市场各筛了谁</summary>
<div class="box">
<ul class="tight" style="margin:0">
<li><b>A 股：</b>全市场 {MK["A"]["sample"]:,} 家（沪深主板 / 创业板 / 科创板 / 北交所，含金融，剔除 ST 与退市）。</li>
<li><b>港股：</b>五年年报齐全且市值 ≥ 50 亿港元的 <b>{MK["HK"]["sample"]} 家</b>（非金融 {MK["HK"]["nonfin"]} / 金融 {MK["HK"]["fin"]}）——<b>不是全市场</b>，小于 50 亿的没进来。</li>
<li><b>美股：</b>6,013 家覆盖 → 五年齐全 4,221 → 有行情 3,802 → 五年 EPS 全正 1,188 → <b>基础样本 {MK["US"]["sample"]:,}</b>（非金融 {MK["US"]["nonfin"]} / 金融 {MK["US"]["fin"]}）；只含美元报表（本币报表会算出 5,000%+ 的假股息率）。</li>
</ul></div></details>

<details class="plain"><summary>已知失真（8 条）</summary>
<div class="box">
<ul class="tight" style="margin:0">
<li><b>幸存者偏差：</b>历史窗口只用东财历史年度业绩库里仍有记录的公司，已退市者可能整条缺失，所以「{HS["n_ever"]} 家里 {HS["n_still"]} 家今天还在现行名单」是<b>乐观上限</b>。</li>
<li><b>历史估值是静态 PE</b>（窗口末年收盘价 ÷ 当年 EPS），不是 TTM；只取一个年末点，不是年均。</li>
<li><b>历史窗口 2021 年起并入中期分红</b>（与现行口径一致）；2020 年及以前没有中期分红缓存，按年度方案计——早年的派息率<b>偏低</b>。历史窗口也没有「最新季报」这一票。</li>
<li><b>送转还原</b>：按「10 送/转 X 派 Y 元」还原到送转后股本，数据库重述过 EPS 的公司派息率有 ±几度误差。</li>
<li><b>港股</b> PE/PB 用「总市值 ÷ (归母净利 ÷ EPS)」反推现价后重算，与行情软件口径有差异；股息率取 {META["latest_annual_year"]} 年末值。<b>财年错位缺口</b>：东财港股库只有 12 月年结公司的「年报」行，3 月底年结的公司（阿里巴巴-W 等财年错位样本）整家缺位——港股 35 家不含任何 3 月年结公司。</li>
<li><b>美股</b> 只纳入美元报表——人民币 / 港元报表的中概 ADR（阿里、拼多多、百度、富途等）不在样本；这些 ADR 现金流量表「股息支付」为本币金额，与美元市值相除会虚高 6–7 倍，不过滤会把股息率算错，故直接排除。</li>
<li><b>美股</b>：① 只含美元报表；② MLP 的股息含少数股东分配（派息率虚高）；③ 回购致负净资产（ROE 失真，评分已按 100% 封顶）；④ {sum(1 for x in US_S if x.get("mcap") is not None and x["mcap"] < 10)} 家市值 &lt; 10 亿美元；⑤ 大银行无指标，金融只 {MK["US"]["fin"]} 家通过。</li>
<li><b>A/H 重复 {TOT["dup"]} 家</b>（{"、".join(TOT["dup_names"])}）已在标签里标 A+H；北交所 4 家（同力股份、广咨国际、明阳科技、迅安科技）保留在 A 股名单。</li>
<li><b>机械筛选不回答</b>护城河、生意结构、成长来源、管理层。</li>
</ul></div></details>
''')

P.append(f'''
<div class="foot">
数据快照 {SNAP} ｜ 研究名录，不构成投资建议、不含目标价、不预测收益。<br>
复现：<code>python pipeline/screening/scripts/run.py</code>（口径 <code>pipeline/screening/config/rules.json</code>）｜ <a href="../index.html">公司卡片目录（178 家）</a> · <a href="样板案例-可口可乐与苹果.html">样板案例复盘（13 例）</a> · <a href="AI协作与交接记录.html">AI 协作与交接记录</a>
</div>
</div>
</body>
</html>
''')

html = "".join(P)
OUT.parent.mkdir(parents=True, exist_ok=True)
io.open(str(OUT), "w", encoding="utf-8", newline="\n").write(html)
print("written", len(html), "chars ->", OUT)
print("A", len(A_S), "HK", len(HK_S), "US", len(US_S), "uniq", TOT["uniq"], "dup", TOT["dup"],
      "ever", HS["n_ever"], "still", HS["n_still"])
