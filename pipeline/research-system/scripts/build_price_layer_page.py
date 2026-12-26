# -*- coding: utf-8 -*-
"""价格层单页看板（KDJ-J 极简版，单文件 HTML）。

输入：output/market_review/价格层复核-{as_of}.json（market_review.py 或 dsm_daily.py 生成）
输出：output/market_review/价格层看板-{as_of}.html；复制到本期交付 价格层定期复核-{as_of}.html

页面只做展示与筛选：按 J 信号、较昨日变化、与季报红交叉筛选，支持紧凑视图与当前筛选 CSV 导出。
"""
from __future__ import annotations

import csv
import html
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
MRO = ROOT / "output" / "market_review"
from src import periods  # noqa: E402
WS = periods.resolve().workspace


def _latest() -> Path:
    files = sorted(MRO.glob("价格层复核-*.json"))
    if not files:
        raise SystemExit("缺少 价格层复核-*.json，请先运行 market_review.py 或 dsm_daily.py")
    return files[-1]


def _badge(lv: str) -> str:
    cls = {"红": "b-bad", "黄": "b-warn", "绿": "b-good"}.get(lv, "b-na")
    return f'<span class="b {cls}">{html.escape(lv)}</span>'


def _jcell(r: dict) -> str:
    d, w, m = r.get("日J"), r.get("周J"), r.get("月J")
    if d is None:
        return '<span class="mut">—</span>'
    tag = r.get("J信号") or ""
    cls = "j-bad" if tag in ("三周期共振超卖", "三周期共振新低") else ("j-warn" if d < 20 else ("j-hot" if d > 80 else ""))
    lab = f'<span class="jtag">{html.escape(tag)}</span>' if tag else ""
    ws = f"{w:.1f}" if w is not None else "—"
    ms = f"{m:.1f}" if m is not None else "—"
    return (f'<span class="j {cls}">{d:.1f}</span>'
            f'<span class="jw">{ws} / {ms}</span>{lab}')


def _chgcell(r: dict) -> str:
    sc = r.get("信号变化") or "—"
    ck = r.get("change_kind") or ""
    cls = {"new_os": "c-newos", "exit_os": "c-exitos", "new_hot": "c-newhot", "exit_hot": "c-exithot"}.get(ck, "c-none")
    pd_ = r.get("昨日日J")
    dlt = r.get("日J变化")
    sub = ""
    if pd_ is not None:
        sub = f"昨 {pd_:.1f}" + (f"（{dlt:+.1f}）" if dlt is not None else "")
    return f'<span class="chg {cls}">{html.escape(sc)}</span><span class="jw">{html.escape(sub)}</span>'


def _row(r: dict) -> str:
    d = r.get("日J")
    tag = r.get("J信号") or ""
    q3 = r.get("季报级别") or "—"
    attrs = []
    if d is not None and d < 20:
        attrs.append('data-j20="1"')
    if d is not None and d < 0:
        attrs.append('data-j0="1"')
    if tag in ("三周期共振超卖", "三周期共振新低"):
        attrs.append('data-jreso="1"')
    if d is not None and d > 80:
        attrs.append('data-jhot="1"')
    if tag in ("三周期共振超卖", "三周期共振新低") and q3 == "红":
        attrs.append('data-jq3="1"')
    if r.get("change_kind") == "new_os":
        attrs.append('data-newos="1"')
    if r.get("change_kind") == "exit_os":
        attrs.append('data-leaveos="1"')
    num = lambda v, dg=2: f"{v:.{dg}f}" if v is not None else "—"  # noqa: E731
    return (
        '<tr' + ("".join(" " + a for a in attrs)) + f' data-k="{html.escape(r["名称"] + " " + r["代码"])}">'
        f'<td class="nm"><b>{html.escape(r["名称"])}</b><i>{html.escape(r["代码"])}</i></td>'
        f'<td class="col-grp">{html.escape(r["分组"])}</td>'
        f'<td>{_badge(q3)}</td>'
        f'<td class="num">{num(r.get("收盘"), 2)}</td>'
        f'<td>{_jcell(r)}</td>'
        f'<td>{_chgcell(r)}</td>'
        f'<td class="rs col-act">{html.escape(r.get("建议动作") or "—")}</td>'
        "</tr>"
    )


def build() -> Path:
    src = _latest()
    D = json.loads(src.read_text(encoding="utf-8"))
    as_of, rows = D["as_of"], D["rows"]
    c = D["counts"]
    n = D["total"]
    period = D.get("period", periods.resolve().period)
    source_label = D.get("source_label") or "daily-stock-metrics 每日行情"
    n_newos = sum(1 for r in rows if r.get("change_kind") == "new_os")
    n_leaveos = sum(1 for r in rows if r.get("change_kind") == "exit_os")
    body = "".join(_row(r) for r in rows)
    ins = "、".join(html.escape(r["名称"] + "（" + r["代码"] + "）") for r in rows if r.get("J信号") == "数据不足") or "无"
    export_fields = ["代码", "名称", "分组", "季报级别", "最新交易日", "收盘", "日J", "周J", "月J", "昨日日J", "J信号", "信号变化", "建议动作"]
    export_rows = [{k: r.get(k) for k in export_fields} for r in rows]
    export_json = json.dumps({"fields": export_fields, "rows": export_rows}, ensure_ascii=False).replace("</", "<\\/")

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>价格层定期复核 · KDJ-J（{as_of}）</title>
<style>
:root{{--bg:#f6f7f9;--card:#fff;--line:#e3e6ea;--tx:#1c2430;--mut:#6b7684;--bad:#c0392b;--bad-bg:#fdecea;--warn:#9a6700;--warn-bg:#fff5d6;--good:#1b7a43;--good-bg:#e8f5ec;--na:#5b6472;--na-bg:#eef0f3;--acc:#1f5fa8;}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--tx);font:14px/1.55 -apple-system,"Segoe UI","Microsoft YaHei","PingFang SC",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto;padding:22px 20px 48px}}
h1{{font-size:22px;margin:0 0 4px}}
a{{color:var(--acc);text-decoration:none}}
.sub{{color:var(--mut);font-size:13px}}
.meta{{margin:8px 0 12px;color:var(--mut);font-size:13px}}
.note{{background:#fff;border:1px solid var(--line);border-left:3px solid var(--acc);border-radius:8px;padding:10px 14px;font-size:13px;color:#33404f;margin-bottom:16px}}
.kpis{{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:10px 0 14px}}
.kpi{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}}
.kpi.alt{{border-color:#e7c9c5;background:#fffafa}}
.k-h{{font-size:12px;color:var(--mut)}}
.k-n{{font-size:26px;font-weight:700;line-height:1.25}}
.k-s{{font-size:12px;color:var(--mut)}}
.kpi.alt .k-n{{color:var(--bad)}}
.bar{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:6px 0 8px}}
.chip{{border:1px solid var(--line);background:#fff;border-radius:999px;padding:5px 12px;cursor:pointer;font-size:13px}}
.chip.on{{background:#1c2430;color:#fff;border-color:#1c2430}}
.btn{{border:1px solid #c9d6e8;background:#fff;color:var(--acc);border-radius:8px;padding:5px 11px;cursor:pointer;font-size:12.5px}}
.btn.on{{background:var(--acc);color:#fff;border-color:var(--acc)}}
#q{{margin-left:auto;border:1px solid var(--line);border-radius:8px;padding:6px 10px;width:200px;font-size:13px}}
.b{{display:inline-block;min-width:20px;text-align:center;border-radius:6px;padding:1px 6px;font-size:12px;font-weight:600}}
.b-bad{{background:var(--bad-bg);color:var(--bad)}}
.b-warn{{background:var(--warn-bg);color:var(--warn)}}
.b-good{{background:var(--good-bg);color:var(--good)}}
.b-na{{background:var(--na-bg);color:var(--na)}}
.tbl{{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:auto;max-height:72vh}}
table{{border-collapse:collapse;width:100%;font-size:13px}}
th{{position:sticky;top:0;background:#f0f2f5;text-align:left;padding:8px 9px;font-weight:600;white-space:nowrap;z-index:1;border-bottom:1px solid var(--line)}}
td{{padding:7px 9px;border-bottom:1px solid #eef0f3;vertical-align:top}}
td.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
td.nm b{{display:block;font-weight:600}}
td.nm i{{font-style:normal;color:var(--mut);font-size:12px}}
td.rs{{color:#48525f;max-width:420px;line-height:1.45}}
tr[data-jq3="1"] td:first-child{{box-shadow:inset 3px 0 0 var(--bad)}}
tr[data-jreso="1"]{{background:#fffafa}}
.mut{{color:#9aa3ad}}
.j{{display:inline-block;min-width:46px;text-align:right;font-variant-numeric:tabular-nums;font-weight:600}}
.j-bad{{color:var(--bad)}}
.j-warn{{color:var(--warn)}}
.j-hot{{color:var(--bad)}}
.jw{{display:block;color:var(--mut);font-size:11.5px;font-variant-numeric:tabular-nums}}
.jtag{{display:inline-block;margin-top:1px;font-size:11px;color:var(--bad);border:1px solid #efc7c2;border-radius:4px;padding:0 4px;white-space:nowrap}}
.chg{{display:inline-block;font-size:12px;font-weight:600;border-radius:4px;padding:1px 6px;white-space:nowrap}}
.c-newos{{background:var(--warn-bg);color:var(--warn)}}
.c-exitos{{background:var(--good-bg);color:var(--good)}}
.c-newhot{{background:var(--bad-bg);color:var(--bad)}}
.c-exithot{{background:var(--na-bg);color:var(--na)}}
.c-none{{color:var(--mut)}}
body.compact .col-act,body.compact .col-grp{{display:none}}
body.compact td{{padding:5px 7px}}
.hidden{{display:none}}
.foot{{margin-top:14px;color:var(--mut);font-size:12.5px;line-height:1.7}}
.cnt{{color:var(--mut);font-size:12.5px;margin:4px 0 6px}}
@media (max-width:860px){{.kpis{{grid-template-columns:repeat(2,1fr)}}#q{{width:100%;margin-left:0}}}}
</style>
</head>
<body>
<div class="wrap">
<h1>价格层定期复核 · KDJ-J（{as_of}）</h1>
<div class="sub">A股研究总单 {n} 家 ｜ 数据：{html.escape(source_label)} ｜ 季报参照：{html.escape(period)} ｜ <a href="../index.html">← 返回入口页</a> · <a href="季度变化-{html.escape(period)}.html">季度变化与待办</a></div>
<div class="meta">规则 <code>market_review_rules.json</code> v{html.escape(D["rule_version"])} ｜ <a href="价格层复核-{as_of}.csv">下载全量 CSV</a> · <a href="价格层复核-{as_of}.md">阅读报告</a></div>
<div class="note"><b>这是什么：</b>季度复核看<b>财报</b>（季报三色红/黄/绿）；价格层只看<b>一个技术指标</b>——KDJ(9,3,3) 的 J 值（J=3K−2D；周线按周一~周日、月线按自然月由日线重采样后同式重算）。<b>月线/周线的红黄绿已撤掉</b>，两层并列、不叠加为单一分数。<br>
<b>怎么读：</b>J&lt;20 超卖、J&lt;0 新低、J&gt;80 超买；日/周/月同时 &lt;20 = <b>三周期共振超卖</b>（{c["三周期共振超卖"]} 家）。<b>J 超卖 ≠ 买点</b>：下跌趋势中可钝化多日；若同时季报红，优先回原文核对（左侧红条标出）。只作观察，不输出买卖建议、不改研究结论与证据台账。</div>

<div class="kpis">
  <div class="kpi"><div class="k-h">日J &lt; 20（超卖）</div><div class="k-n">{c["日J<20"]}</div><div class="k-s">占可判 {n - c["数据不足"]} 家的 {100 * c["日J<20"] / max(1, n - c["数据不足"]):.1f}%</div></div>
  <div class="kpi alt"><div class="k-h">三周期共振超卖</div><div class="k-n">{c["三周期共振超卖"]}</div><div class="k-s">日/周/月 J 同时 &lt;20，重点观察</div></div>
  <div class="kpi"><div class="k-h">日J &lt; 0（深度超卖）</div><div class="k-n">{c["日J<0"]}</div><div class="k-s">可能尚未止跌，不列低吸候选</div></div>
  <div class="kpi"><div class="k-h">日J &gt; 80（超买）</div><div class="k-n">{c["日J>80"]}</div><div class="k-s">不追高，只观察</div></div>
  <div class="kpi"><div class="k-h">数据不足</div><div class="k-n">{c["数据不足"]}</div><div class="k-s">上市不足 120 交易日不判 J</div></div>
</div>

<div class="bar" id="bar">
  <button class="chip on" data-f="all">全部 {n}</button>
  <button class="chip" data-f="jreso">共振超卖 {c["三周期共振超卖"]}</button>
  <button class="chip" data-f="j20">J&lt;20 超卖 {c["日J<20"]}</button>
  <button class="chip" data-f="j0">J&lt;0 深度超卖 {c["日J<0"]}</button>
  <button class="chip" data-f="jq3">共振且季报红</button>
  <button class="chip" data-f="jhot">J&gt;80 超买 {c["日J>80"]}</button>
  <button class="chip" data-f="newos">较昨日新入超卖 {n_newos}</button>
  <button class="chip" data-f="leaveos">较昨日脱离超卖 {n_leaveos}</button>
</div>
<div class="bar">
  <button class="btn" id="compactBtn" type="button">紧凑视图：关</button>
  <button class="btn" id="exportBtn" type="button">导出当前筛选 CSV</button>
  <input id="q" placeholder="搜索公司名 / 代码">
</div>
<div class="cnt" id="cnt"></div>

<div class="tbl" id="tw">
<table>
<thead><tr><th>公司</th><th class="col-grp">分组</th><th>季报</th><th>收盘</th><th>J值 日<span class="mut">（周/月）</span></th><th>较昨日</th><th class="col-act">建议动作</th></tr></thead>
<tbody>{body}</tbody>
</table>
</div>

<div class="foot">
<b>边界：</b>周/月 J 值由日线按自然周/自然月聚合后重算，不是 5/20 交易日滚动窗；昨日 J 与信号变化来自前一交易日同口径重算结果。<br>
上市不足 120 个交易日者不判 J（本期 {ins}）。J 值与阈值沿用 <code>daily-stock-metrics</code> 同源口径（腾讯前复权日 K，北交所 920 段采用新浪日 K 补足）。<br>
只做提示与观察，不构成买卖建议，不自动改研究结论与证据台账。在线每日由 GitHub Actions 自动刷新。
</div>
</div>
<script>
(function(){{
  var f='all', q='';
  var rows=Array.prototype.slice.call(document.querySelectorAll('#tw tbody tr'));
  var chips=Array.prototype.slice.call(document.querySelectorAll('#bar .chip'));
  function apply(){{
    var shown=0, reso=0;
    for(var i=0;i<rows.length;i++){{
      var r=rows[i], ok=true;
      if(f!=='all'){{ ok=r.getAttribute('data-'+f)==='1'; }}
      if(ok && q){{ ok=(r.getAttribute('data-k')||'').toLowerCase().indexOf(q)>=0; }}
      if(ok){{ r.classList.remove('hidden'); shown++; if(r.getAttribute('data-jreso')==='1') reso++; }}
      else{{ r.classList.add('hidden'); }}
    }}
    document.getElementById('cnt').textContent='当前显示 '+shown+' 家'+(reso?'（其中三周期共振超卖 '+reso+' 家）':'');
  }}
  for(var c=0;c<chips.length;c++){{
    chips[c].addEventListener('click',function(){{
      f=this.getAttribute('data-f');
      for(var k=0;k<chips.length;k++) chips[k].classList.remove('on');
      this.classList.add('on');
      apply();
    }});
  }}
  document.getElementById('q').addEventListener('input',function(){{ q=this.value.trim().toLowerCase(); apply(); }});
  var ck='guanqi.price.compact';
  function setCompact(on){{
    document.body.classList.toggle('compact', on);
    var b=document.getElementById('compactBtn');
    b.classList.toggle('on', on);
    b.textContent='紧凑视图：'+(on?'开':'关');
    try{{ localStorage.setItem(ck, on?'1':'0'); }}catch(e){{}}
  }}
  try{{ setCompact(localStorage.getItem(ck)==='1'); }}catch(e){{}}
  document.getElementById('compactBtn').onclick=function(){{ setCompact(!document.body.classList.contains('compact')); }};
  document.getElementById('exportBtn').onclick=function(){{
    var data={export_json};
    var idx=[];
    for(var i=0;i<rows.length;i++) if(!rows[i].classList.contains('hidden')) idx.push(i);
    function cell(v){{ var s=(v===null||v===undefined)?'':String(v); return '"'+s.replace(/"/g,'""')+'"'; }}
    var lines=[data.fields.map(cell).join(',')];
    for(var j=0;j<idx.length;j++){{ var r=data.rows[idx[j]]; lines.push(data.fields.map(function(k){{return cell(r[k]);}}).join(',')); }}
    var blob=new Blob([String.fromCharCode(0xFEFF)+lines.join('\\r\\n')], {{type:'text/csv;charset=utf-8'}});
    var a=document.createElement('a');
    a.href=URL.createObjectURL(blob);
    a.download='价格层复核-筛选-{as_of}.csv';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function(){{ URL.revokeObjectURL(a.href); }}, 1000);
  }};
  apply();
}})();
</script>
</body>
</html>
"""
    out = MRO / f"价格层看板-{as_of}.html"
    out.write_text(page, encoding="utf-8")
    WS.mkdir(parents=True, exist_ok=True)
    root_copy = WS / f"价格层定期复核-{as_of}.html"
    shutil.copyfile(out, root_copy)
    for ext in ("csv", "md"):
        shutil.copyfile(MRO / f"价格层复核-{as_of}.{ext}", WS / f"价格层复核-{as_of}.{ext}")
    print(f"[price-page] {out.name} rows={len(rows)} -> {out.stat().st_size} bytes; delivery={root_copy.name}")
    return out


if __name__ == "__main__":
    build()
