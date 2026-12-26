# -*- coding: utf-8 -*-
"""生成「季度变化 + 待办清单」一页（单文件 HTML + Markdown）。

待办勾选状态只存本机浏览器 localStorage（键 guanqi.todos.<period>），
不写证据台账、不写 data/*、不改变 verified，也不回写 research-system/output。
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import periods, quarterly_data  # noqa: E402


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def render_md(d: dict) -> str:
    P, Q, DATE = d["period"], d["q"], d["date_tag"]
    ql, pr, va, ad, rl = d["quarterly"], d["price"], d["valuation"], d["additions"], d["redlines"]
    L = []
    A = L.append
    A(f"# 季度变化与待办 · {P}\n\n")
    A(f"> 版次 {DATE} ｜ 价格层截至 {d['as_of']} ｜ 核对截止 **{d['deadline']}**（{d['trading_days']} 个交易日内回原文核对）\n\n")
    A("## 一、一句话看本季\n\n")
    A(f"- 财报层（{P}，{ql['total']} 家）：绿 **{ql['levels'].get('绿',0)}** / 黄 **{ql['levels'].get('黄',0)}** / 红 **{ql['levels'].get('红',0)}**；"
      f"其中估值仪表盘 2.2 覆盖 105 家为绿 {va['levels'].get('绿',0)} / 黄 {va['levels'].get('黄',0)} / 红 {va['levels'].get('红',0)}。\n")
    pc = pr["counts"]
    A(f"- 价格层（KDJ-J 极简版，{d['as_of']}，{pr['total']} 家）：日J<20 **{pc.get('日J<20',0)}**、周J<20 **{pc.get('周J<20',0)}**、"
      f"月J<20 **{pc.get('月J<20',0)}**、三周期共振超卖 **{pc.get('三周期共振超卖',0)}**、日J>80 **{pc.get('日J>80',0)}**。\n")
    A(f"- 待办：**{d['todo_count']} 项**（季报红灯 {len(ql['red'])} 家 + 价格×财报交叉 {len(pr['cross'])} 家），"
      f"须在 {d['deadline']} 前回原文核对。\n")
    A(f"- 覆盖与研究队列不变：原 {rl['base_cards']} 张初筛卡 + 增补 {ad['total']} 张 P1 = **{rl['combined_cards']} 张**（P1 {rl['p1_combined']} 张）；"
      f"证据台账 **{rl['evidence_count']} 条**、`verified` **{rl['verified']}**、人工签认 **{'有' if rl['signoff_exists'] else '0'}**。\n\n")

    A("## 二、本季变化\n\n")
    if d["prev_period"]:
        tr = ql["transitions"]
        if tr:
            A(f"与 {d['prev_period']} 相比的级别迁移：" + "、".join(f"{k} **{v}** 家" for k, v in sorted(tr.items())) + "。\n\n")
            if ql["worsened"]:
                A("**转弱名单**（需优先关注）：\n\n")
                A("| 公司（代码） | 分组 | 变化 | 触发项 |\n| --- | --- | --- | --- |\n")
                for x in ql["worsened"][:40]:
                    A(f"| {x['名称']}（{x['代码']}） | {x['分组']} | {x['旧']}→{x['新']} | {esc(x['触发项'])} |\n")
                A("\n")
            if ql["improved"]:
                A(f"**转好名单**：{len(ql['improved'])} 家（详见 `output/periodic_review/review_ledger.json`）。\n\n")
        else:
            A(f"与 {d['prev_period']} 相比无级别迁移（同一期或首期基线）。\n\n")
        A(f"> 累计连黄/连红留痕见 `output/periodic_review/review_ledger.json`；本报告只呈现当期与迁移摘要。\n\n")
    else:
        A("首期基线，无上期对照。\n\n")

    A("## 三、待办清单（回原文核对）\n\n")
    A(f"勾选状态保存在本机浏览器（`guanqi.todos.{P}`），**不写入证据台账、不改变 verified**。\n\n")
    A("| # | 公司（代码） | 事项 | 触发项 / 交叉提示 | 截止 | 核对结论 |\n| ---: | --- | --- | --- | --- | --- |\n")
    for i, t in enumerate(d["todos"], 1):
        A(f"| {i} | {t['name']}（{t['code']}） | {t['kind']} | {esc(t['reason'])} | {t['deadline']} | ☐ 待核 |\n")
    A("\n")
    A("## 四、两层并列与边界\n\n")
    A("- 财报层看季报三色（`config/review_rules.json`）；价格层只看 KDJ 的 J 值（`config/market_review_rules.json` v2.0.0）；两层**并列、不叠加为单一分数**。\n")
    A("- **J 超卖 ≠ 买点**；下跌趋势中 J 可钝化。不输出买卖建议、目标价，不自动改研究结论与证据台账。\n")
    A("- 书中阈值（25x/16x/2:1 等）仅作问句与反方，不生成评级或目标价。\n")
    A("- 下季只需双击 `季度更新.cmd`（或运行 `python scripts/quarterly_update.py --period <下期>`），不改任何 `.py`。\n")
    return "".join(L)


def render_html(d: dict) -> str:
    P, Q, DATE = d["period"], d["q"], d["date_tag"]
    ql, pr, va, ad, rl = d["quarterly"], d["price"], d["valuation"], d["additions"], d["redlines"]
    pc = pr["counts"]
    tr = ql["transitions"]
    worsened_rows = "".join(
        f"<tr><td>{esc(x['名称'])}<span class='code'>{esc(x['代码'])}</span></td><td>{esc(x['分组'])}</td>"
        f"<td><span class='pill'>{esc(x['旧'])}→{esc(x['新'])}</span></td><td>{esc(x['触发项'])}</td></tr>"
        for x in ql["worsened"][:40])
    change_block = (
        (f"<div class='sec-h'>较 {esc(d['prev_period'])} 的级别迁移</div><div class='chips'>"
         + "".join(f"<span class='chip'>{esc(k)} <b>{v}</b></span>" for k, v in sorted(tr.items()))
         + "</div>"
         + (f"<table><thead><tr><th>转弱名单</th><th>分组</th><th>迁移</th><th>触发项</th></tr></thead><tbody>{worsened_rows}</tbody></table>"
            if worsened_rows else "<p class='muted'>无转弱名单。</p>"))
        if d["prev_period"] else "<p class='muted'>首期基线，无上期对照。</p>"
    )
    todos_json = json.dumps(d["todos"], ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>季度变化与待办 · {P} · 观企</title>
<style>
:root{{--bg:#f6f8fb;--ink:#17212b;--muted:#5b6874;--line:#e3e8ef;--blue:#1d5fd6;--green:#177245;--greenbg:#e9f7ef;--amber:#9a5b00;--amberbg:#fff5e0;--red:#b42318;--redbg:#fdecea}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font-family:"Microsoft YaHei","PingFang SC",sans-serif;font-size:13px;line-height:1.55}}
.wrap{{max-width:1280px;margin:0 auto;padding:20px 16px 60px}}
.hero{{background:linear-gradient(135deg,#fff,#eef5ff);border:1px solid var(--line);border-radius:12px;padding:18px 22px;margin-bottom:12px}}
.hero h1{{margin:0 0 6px;font-size:22px}}.muted{{color:var(--muted);font-size:12.2px}}
.top{{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}}
.btn{{display:inline-block;background:var(--blue);color:#fff;padding:8px 14px;border-radius:7px;text-decoration:none;font-weight:700;font-size:12.6px}}
.btn.ghost{{background:#fff;color:var(--blue);border:1px solid #c6d9f8}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:9px;margin:12px 0}}
.kpi{{background:#fff;border:1px solid var(--line);border-top:3px solid var(--blue);border-radius:9px;padding:10px 12px}}
.kpi b{{font-size:22px;display:block}}.kpi span{{font-size:11.5px;color:var(--muted)}}
.kpi.g{{border-top-color:var(--green)}}.kpi.a{{border-top-color:#c48900}}.kpi.r{{border-top-color:var(--red)}}.kpi.p{{border-top-color:#6941c6}}
.panel{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:10px 0}}
.sec-h{{font-weight:700;font-size:14.5px;margin:0 0 10px;color:var(--ink)}}
.chips{{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:10px}}
.chip{{background:#f2f5fa;border:1px solid var(--line);border-radius:20px;padding:3px 10px;font-size:12px;color:var(--muted)}}
.chip b{{color:var(--ink)}}
table{{width:100%;border-collapse:collapse;font-size:12.3px}}
th,td{{border-bottom:1px solid var(--line);padding:7px 8px;text-align:left;vertical-align:top}}
th{{background:#f8fafc;color:var(--muted);font-weight:700;white-space:nowrap}}
.code{{color:var(--muted);font-size:11px;margin-left:6px}}
.pill{{display:inline-block;background:var(--redbg);color:var(--red);border-radius:4px;padding:1px 6px;font-size:11px;font-weight:700}}
.bar{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:10px}}
.bar button{{background:#fff;border:1px solid var(--line);border-radius:6px;padding:5px 10px;cursor:pointer;font-size:12px}}
.bar button.on{{background:var(--blue);color:#fff;border-color:var(--blue)}}
.progress{{flex:1;min-width:180px;height:8px;background:#eef2f7;border-radius:6px;overflow:hidden}}
.progress i{{display:block;height:100%;background:var(--green);width:0;transition:width .2s}}
.todo{{display:flex;gap:10px;align-items:flex-start;padding:10px 6px;border-bottom:1px solid var(--line)}}
.todo:last-child{{border-bottom:0}}
.todo input{{margin-top:3px;width:16px;height:16px;accent-color:var(--green);cursor:pointer}}
.todo .body{{flex:1}}
.todo .t1{{font-weight:700}}
.todo .t2{{color:var(--muted);font-size:12px}}
.todo select{{border:1px solid var(--line);border-radius:5px;padding:3px 6px;font-size:11.8px;background:#fff}}
.todo.done .t1{{text-decoration:line-through;color:var(--muted)}}
.tag{{display:inline-block;background:var(--redbg);color:var(--red);border-radius:4px;padding:1px 6px;font-size:11px;margin-right:6px}}
.tag.x{{background:var(--amberbg);color:var(--amber)}}
.note{{background:#fff;border-left:3px solid var(--blue);padding:9px 12px;border-radius:0 6px 6px 0;color:var(--muted);font-size:12px;margin-top:12px}}
a{{color:var(--blue)}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:9px}}
.entry{{display:block;background:#fff;border:1px solid var(--line);border-radius:8px;padding:11px 13px;text-decoration:none}}
.entry b{{display:block;color:var(--ink);font-size:13px;margin-bottom:3px}}
</style></head><body><div class="wrap">
<div class="hero">
  <h1>季度变化与待办 · {P}</h1>
  <div class="muted">版次 {DATE} ｜ 价格层截至 {esc(d['as_of'])} ｜ 核对截止 <b>{esc(d['deadline'])}</b>（{d['trading_days']} 个交易日内回原文核对） ｜ <a href="../index.html">← 返回唯一入口页</a></div>
  <div class="top"><a class="btn" href="#todo">直达待办清单（{d['todo_count']}）</a><a class="btn ghost" href="{d['valuation_html']}">估值提醒 2.2</a><a class="btn ghost" href="{esc(d['price_layer_html'])}">价格层看板</a><a class="btn ghost" href="{esc(d['workbench_html'])}">研究队列工作台</a></div>
</div>
<div class="cards">
  <div class="kpi g"><b>{ql['levels'].get('绿',0)}</b><span>财报层绿（{P} / {ql['total']}）</span></div>
  <div class="kpi a"><b>{ql['levels'].get('黄',0)}</b><span>财报层黄</span></div>
  <div class="kpi r"><b>{ql['levels'].get('红',0)}</b><span>财报层红 · 待核对</span></div>
  <div class="kpi p"><b>{pc.get('三周期共振超卖',0)}</b><span>价格层共振超卖（J&lt;20）</span></div>
  <div class="kpi"><b>{va['levels'].get('红',0)}</b><span>估值盘 105 家季报红</span></div>
  <div class="kpi"><b>{rl['combined_cards']}</b><span>研究队列（P1 {rl['p1_combined']}）</span></div>
</div>
<div class="panel"><div class="sec-h">一、本季变化</div>{change_block}</div>
<div class="panel" id="todo"><div class="sec-h">二、待办清单（回原文核对）</div>
  <div class="muted" style="margin-bottom:8px">勾选与核对结论只存本机浏览器（<code>guanqi.todos.{P}</code>），<b>不写入证据台账、不改变 verified</b>。</div>
  <div class="bar">
    <button id="fAll" class="on">全部</button><button id="fOpen">未完成</button><button id="fDone">已完成</button>
    <span class="muted" id="cnt"></span><div class="progress"><i id="pg"></i></div>
    <button id="reset">清空勾选</button>
  </div>
  <div id="list"></div>
</div>
<div class="panel"><div class="sec-h">三、交付面直达</div><div class="grid">
  <a class="entry" href="../index.html"><b>观企 · 本季度（入口页）</b><span class="muted">一页看清本季状态与下一步</span></a>
  <a class="entry" href="{d['valuation_html']}"><b>估值提醒仪表盘 2.2</b><span class="muted">估值 × 基本面 × 机构预期 + {P} 季报列</span></a>
  <a class="entry" href="{esc(d['price_layer_html'])}"><b>价格层 · KDJ-J 极简版</b><span class="muted">日/周/月 J 值与超卖观察名单</span></a>
  <a class="entry" href="{esc(d['workbench_html'])}"><b>研究队列工作台</b><span class="muted">{rl['combined_cards']} 张任务卡 · P1 {rl['p1_combined']}</span></a>
  <a class="entry" href="{esc(d['additions']['cards_html'])}"><b>P1 深研任务卡（增补 {ad['total']} 家）</b><span class="muted">只列事实与待验证问题</span></a>
  <a class="entry" href="季度变化-{P}.md"><b>本季变化 · Markdown</b><span class="muted">可复制、可归档的一页摘要</span></a>
</div></div>
<div class="note">两层并列、不叠加：财报层看季报三色（<code>config/review_rules.json</code>），价格层只看 KDJ 的 J 值（<code>config/market_review_rules.json</code> v2.0.0）。<b>J 超卖 ≠ 买点</b>；下跌趋势中 J 可钝化。不输出买卖建议、目标价，不自动改研究结论与证据台账。下季双击 <code>季度更新.cmd</code> 即可，不改任何 .py。</div>
</div><script>
const KEY='guanqi.todos.{P}';
const TODOS={todos_json};
let state={{}};try{{state=JSON.parse(localStorage.getItem(KEY)||'{{}}')}}catch(e){{state={{}}}}
let filter='all';
function save(){{localStorage.setItem(KEY,JSON.stringify(state))}}
function render(){{
  const box=document.getElementById('list');
  const rows=TODOS.filter(t=>filter==='all'||(filter==='open'?!state[t.id]?.done:!!state[t.id]?.done));
  box.innerHTML=rows.map((t,i)=>{{
    const s=state[t.id]||{{}};
    return `<div class="todo ${{s.done?'done':''}}" data-id="${{t.id}}">
      <input type="checkbox" ${{s.done?'checked':''}} aria-label="完成核对">
      <div class="body"><div class="t1"><span class="tag ${{t.kind.indexOf('交叉')>=0?'x':''}}">${{t.kind}}</span>${{t.name}}<span class="code">${{t.code}}</span></div>
      <div class="t2">${{t.reason}}</div>
      <div class="t2">截止 ${{t.deadline}}${{t.streak_red?' · 连续红灯 '+t.streak_red+' 季':''}} ｜ 建议动作：${{t.action}}</div></div>
      <select aria-label="核对结论"><option value="">核对结论…</option><option value="确认恶化" ${{s.conclusion==='确认恶化'?'selected':''}}>确认恶化 → 降观察池</option><option value="维持" ${{s.conclusion==='维持'?'selected':''}}>维持</option><option value="待核" ${{s.conclusion==='待核'?'selected':''}}>待核</option></select>
    </div>`;
  }}).join('')||'<p class="muted">此筛选下无条目。</p>';
  box.querySelectorAll('.todo').forEach(el=>{{
    const id=el.dataset.id;
    el.querySelector('input').onchange=e=>{{state[id]={{...(state[id]||{{}}),done:e.target.checked}};save();render()}};
    el.querySelector('select').onchange=e=>{{state[id]={{...(state[id]||{{}}),conclusion:e.target.value}};save();render()}};
  }});
  const done=TODOS.filter(t=>state[t.id]?.done).length;
  document.getElementById('cnt').textContent=`已完成 ${{done}} / ${{TODOS.length}}`;
  document.getElementById('pg').style.width=(TODOS.length?done/TODOS.length*100:0)+'%';
}}
document.getElementById('fAll').onclick=e=>{{filter='all';setOn(e.target);render()}};
document.getElementById('fOpen').onclick=e=>{{filter='open';setOn(e.target);render()}};
document.getElementById('fDone').onclick=e=>{{filter='done';setOn(e.target);render()}};
document.getElementById('reset').onclick=()=>{{if(confirm('清空本季勾选与核对结论？')){{state={{}};save();render()}}}};
function setOn(b){{document.querySelectorAll('.bar button').forEach(x=>x.classList.remove('on'));b.classList.add('on')}}
render();
</script></body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="")
    ap.add_argument("--date-tag", default="")
    a = ap.parse_args()
    P = periods.resolve(a.period or None, a.date_tag or None)
    d = quarterly_data.load(P)
    md_p, html_p = P.path("changes_md"), P.path("changes_html")
    md_p.write_text(render_md(d), encoding="utf-8")
    html_p.write_text(render_html(d), encoding="utf-8")
    print(f"[changes {P.period}] todos={d['todo_count']} levels={d['quarterly']['levels']} -> {md_p.name}, {html_p.name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
