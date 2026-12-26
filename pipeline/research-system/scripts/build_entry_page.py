# -*- coding: utf-8 -*-
"""生成唯一入口页 index.html「观企 · 本季度」：一页看清本季状态、变化与下一步。

UX：首屏数据新鲜度横幅 + 较上一交易日 J 信号变化摘要 + 可直接勾选（localStorage 同步）的 Top 5 待办。
红线：待办勾选只存本机浏览器 guanqi.todos.<period>，绝不写证据台账、不改 verified。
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


def render(d: dict) -> str:
    P, DATE = d["period"], d["date_tag"]
    ql, pr, va, ad, rl = d["quarterly"], d["price"], d["valuation"], d["additions"], d["redlines"]
    fr = d.get("freshness") or {}
    pc = pr["counts"]
    chg = pr.get("changes") or {}
    tr = ql["transitions"]
    migrate = ("、".join(f"{k} <b>{v}</b> 家" for k, v in sorted(tr.items()))
               if tr else (f"与 {esc(d['prev_period'])} 相比无级别迁移" if d["prev_period"] else "首期基线"))
    D = "本期交付"

    # 新鲜度横幅（注意：放在 <div class="cards"> 之前，文案只含日期、不含报告期字符串）
    stale = bool(fr.get("stale"))
    fresh_cls = "fresh warn" if stale else "fresh ok"
    fresh_text = fr.get("warn") or (
        f"价格数据日期 <b>{esc(fr.get('as_of') or d['as_of'])}</b> · 来源 <b>{esc(fr.get('source') or 'daily-stock-metrics')}</b> · "
        f"覆盖 {esc(fr.get('matched', '—'))}/{esc(fr.get('expected', '—'))} 家"
    )
    run_at = f" · 页面更新 {esc(fr.get('run_at'))}" if fr.get("run_at") else ""
    run_link = (f" · <a href='{esc(fr['run_url'])}' target='_blank' rel='noopener'>查看本次自动更新</a>"
                if fr.get("run_url") else "")
    fresh_html = f"<div class='{fresh_cls}'>{fresh_text}{run_at}{run_link}</div>"

    v_snap = fr.get("valuation_snapshot") or "2026-12-24"
    cards = [
        ("估值提醒仪表盘 2.2", f"估值快照 {v_snap} · {P} 季报列（105 家，随财报季刷新）", f"{D}/{d['valuation_html']}"),
        ("价格层 · KDJ-J 每日看板", f"日/周/月 J 与较昨日信号变化（{pr['total']} 家，截至 {d['as_of']}）", f"{D}/{d['price_layer_html']}"),
        ("研究队列工作台", f"{rl['combined_cards']} 张任务卡 · P1 {rl['p1_combined']} 张", f"{D}/{d['workbench_html']}"),
        ("P1 深研任务卡（增补）", f"{ad['total']} 家 · 只列事实与待验证问题", f"{D}/{ad['cards_html']}"),
        ("季度变化与完整待办", f"{d['todo_count']} 项待核对 · 截止 {d['deadline']}", f"{D}/季度变化-{P}.html"),
        ("季度变化（Markdown 版）", "一页摘要，可复制、可归档", f"{D}/季度变化-{P}.md"),
    ]
    links = "".join(
        f"<a class='entry' href='{esc(u)}'><b>{esc(t)}</b><span class='muted'>{esc(s)}</span></a>"
        for t, s, u in cards)

    # 较昨日 J 信号变化块
    nos_top = "".join(
        f"<span class='mini'><b>{esc(x['名称'])}</b> <span class='muted'>{esc(x['代码'])} · 日J {esc(x['日J'])}"
        + (f" · 季报{esc(x['季报级别'])}" if x.get("季报级别") else "") + "</span></span>"
        for x in (chg.get("new_os_top") or []))
    chg_html = f"""
<div class="panel">
  <h2>较上一交易日 J 信号变化 <a class="more" href="{D}/{esc(d['price_layer_html'])}">进价格层看全部 →</a></h2>
  <div class="chips">
    <span class="chip w">新进入超卖 <b>{chg.get('new_os', 0)}</b> 家</span>
    <span class="chip g">脱离超卖 <b>{chg.get('exit_os', 0)}</b> 家</span>
    <span class="chip r">新进入超买 <b>{chg.get('new_hot', 0)}</b> 家</span>
    <span class="chip">脱离超买 <b>{chg.get('exit_hot', 0)}</b> 家</span>
  </div>
  <div class="minis">{nos_top if nos_top else '<span class="muted">较昨日无新进入超卖标的（非交易日或信号未跨线时属正常）。</span>'}</div>
</div>"""

    # Top 5 待办（与季度变化页共用 guanqi.todos.<P> 与相同 id）
    top_todos = d["todos"][:5]
    todo_items = "".join(
        f"""<label class="todo"><input type="checkbox" data-tid="{esc(t['id'])}">
          <span class="tbody"><span class="tt"><i class="tag {'x' if '交叉' in t['kind'] else ''}">{esc(t['kind'])}</i><b>{esc(t['name'])}</b> <span class="muted">{esc(t['code'])}</span></span>
          <span class="tr">{esc(t['reason'])}</span></span></label>"""
        for t in top_todos)
    todo_html = f"""
<div class="panel" id="topTodos">
  <h2>优先核对 · Top {len(top_todos)} <span class="muted" id="todoProg" style="font-weight:400;font-size:12.5px"></span>
    <a class="more" href="{D}/季度变化-{P}.html">查看全部 {d['todo_count']} 项 →</a></h2>
  <div class="muted" style="margin-bottom:6px">勾选只存本机浏览器，与「季度变化」页自动同步，不写入证据台账。</div>
  {todo_items or '<p class="muted">本期暂无待核对事项。</p>'}
</div>"""

    todos_key = f"guanqi.todos.{P}"
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>观企 · 本季度（{P}）</title>
<style>
:root{{--bg:#f6f8fb;--ink:#17212b;--muted:#5b6874;--line:#e3e8ef;--blue:#1d5fd6;--green:#177245;--greenbg:#e9f7ef;--amber:#9a5b00;--amberbg:#fff5e0;--red:#b42318;--redbg:#fdecea;--purple:#6941c6}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font-family:"Microsoft YaHei","PingFang SC",sans-serif;font-size:13.5px;line-height:1.6}}
.wrap{{max-width:1160px;margin:0 auto;padding:22px 16px 64px}}
.fresh{{border-radius:10px;padding:10px 14px;font-size:13px;margin-bottom:12px;border:1px solid}}
.fresh.ok{{background:var(--greenbg);border-color:#bfe6cd;color:#125a37}}
.fresh.warn{{background:var(--amberbg);border-color:#f0d48a;color:var(--amber)}}
.fresh a{{color:inherit;font-weight:700}}
.hero{{background:linear-gradient(135deg,#fff,#e8f1ff);border:1px solid #d5e3fa;border-radius:14px;padding:22px 24px;margin-bottom:14px}}
.brand{{display:inline-block;color:var(--blue);font-weight:700;letter-spacing:.12em;font-size:12px;margin-bottom:8px}}
.hero h1{{margin:0 0 8px;font-size:30px;letter-spacing:.02em}}
.hero .sub{{color:var(--muted);font-size:13px}}
.cta{{display:flex;gap:10px;flex-wrap:wrap;margin-top:16px}}
.btn{{display:inline-block;background:var(--blue);color:#fff;padding:11px 20px;border-radius:8px;text-decoration:none;font-weight:700;font-size:13.5px}}
.btn.sec{{background:#fff;color:var(--blue);border:1px solid #c6d9f8}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:14px 0}}
.kpi{{background:#fff;border:1px solid var(--line);border-top:3px solid var(--blue);border-radius:10px;padding:12px 14px}}
.kpi b{{font-size:26px;display:block;line-height:1.2}}.kpi span{{font-size:11.8px;color:var(--muted)}}
.kpi.g{{border-top-color:var(--green)}}.kpi.a{{border-top-color:#c48900}}.kpi.r{{border-top-color:var(--red)}}.kpi.p{{border-top-color:var(--purple)}}
.panel{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:12px 0}}
.panel h2{{margin:0 0 10px;font-size:15.5px;display:flex;align-items:baseline;flex-wrap:wrap;gap:8px}}
.more{{margin-left:auto;font-size:12.5px;color:var(--blue);text-decoration:none;font-weight:400}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:10px}}
.entry{{display:block;background:#fff;border:1px solid var(--line);border-radius:9px;padding:13px 15px;text-decoration:none;transition:border-color .15s}}
.entry:hover{{border-color:var(--blue)}}
.entry b{{display:block;font-size:13.5px;color:var(--ink);margin-bottom:4px}}
.muted{{color:var(--muted);font-size:12.2px}}
.row{{display:flex;gap:18px;flex-wrap:wrap;align-items:baseline}}
.pill{{display:inline-block;background:var(--redbg);color:var(--red);border-radius:5px;padding:2px 8px;font-size:11.5px;font-weight:700}}
.chips{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}}
.chip{{background:#f2f5fa;border:1px solid var(--line);border-radius:20px;padding:3px 11px;font-size:12px}}
.chip.w{{background:var(--amberbg);color:var(--amber);border-color:#f0d48a}}
.chip.g{{background:var(--greenbg);color:var(--green);border-color:#bfe6cd}}
.chip.r{{background:var(--redbg);color:var(--red);border-color:#f5c2be}}
.minis{{display:flex;gap:8px;flex-wrap:wrap}}
.mini{{display:inline-block;background:#fafbfc;border:1px solid var(--line);border-radius:7px;padding:4px 9px;font-size:12.3px}}
.todo{{display:flex;gap:10px;align-items:flex-start;padding:9px 4px;border-bottom:1px solid var(--line);cursor:pointer}}
.todo:last-of-type{{border-bottom:0}}
.todo input{{margin-top:3px;width:16px;height:16px;accent-color:var(--green);cursor:pointer}}
.tbody{{display:flex;flex-direction:column;gap:2px}}
.tt{{font-size:13px}}.tr{{color:var(--muted);font-size:12px}}
.todo.done .tt b{{text-decoration:line-through;color:var(--muted)}}
.tag{{font-style:normal;display:inline-block;background:var(--redbg);color:var(--red);border-radius:4px;padding:1px 6px;font-size:11px;margin-right:6px}}
.tag.x{{background:var(--amberbg);color:var(--amber)}}
.note{{background:#fff;border-left:3px solid var(--blue);padding:10px 14px;border-radius:0 7px 7px 0;color:var(--muted);font-size:12.2px;margin-top:14px}}
code{{background:#f0f3f8;padding:1px 5px;border-radius:4px;font-size:11.8px}}
@media(max-width:640px){{.hero{{padding:18px 16px}}.hero h1{{font-size:25px}}}}
</style></head><body><div class="wrap">
{fresh_html}
<div class="hero">
  <div class="brand">观企 · GUANQI</div>
  <h1>本季度 · {P}</h1>
  <div class="sub">版次 {DATE} ｜ 报告期基准日 {esc(d['report_date'])} ｜ 价格层截至 {esc(d['as_of'])} ｜ 红灯回原文核对截止 <b>{esc(d['deadline'])}</b></div>
  <div class="cta">
    <a class="btn" href="#topTodos">先看优先待办（{d['todo_count']} 项）→</a>
    <a class="btn sec" href="{D}/{esc(d['price_layer_html'])}">价格层每日看板</a>
    <a class="btn sec" href="{D}/{esc(d['valuation_html'])}">估值提醒 2.2</a>
  </div>
</div>
<div class="cards">
  <div class="kpi g"><b>{ql['levels'].get('绿',0)}</b><span>财报层绿 · {P}（共 {ql['total']}）</span></div>
  <div class="kpi a"><b>{ql['levels'].get('黄',0)}</b><span>财报层黄 · 关注</span></div>
  <div class="kpi r"><b>{ql['levels'].get('红',0)}</b><span>财报层红 · 须回原文</span></div>
  <div class="kpi p"><b>{pc.get('三周期共振超卖',0)}</b><span>价格层三周期共振超卖</span></div>
  <div class="kpi"><b>{va['levels'].get('红',0)}</b><span>估值盘 105 家季报红</span></div>
  <div class="kpi"><b>{d['todo_count']}</b><span>本季待办（{d['trading_days']} 交易日内）</span></div>
</div>
{todo_html}
{chg_html}
<div class="panel">
  <h2>一句话看本季</h2>
  <div class="row"><span>财报层：绿 <b>{ql['levels'].get('绿',0)}</b> / 黄 <b>{ql['levels'].get('黄',0)}</b> / 红 <b>{ql['levels'].get('红',0)}</b>；
    价格层：日J&lt;20 <b>{pc.get('日J<20',0)}</b>、周J&lt;20 <b>{pc.get('周J<20',0)}</b>、月J&lt;20 <b>{pc.get('月J<20',0)}</b>、日J&gt;80 <b>{pc.get('日J>80',0)}</b>。</span>
    <span class="pill">待办 {d['todo_count']} 项</span></div>
  <div class="muted" style="margin-top:8px">级别迁移：{migrate} ｜ 季报红 × 价格共振超卖交叉：{len(pr['cross'])} 家 ｜ 覆盖：原 {rl['base_cards']} 张 + 增补 {ad['total']} 张 = {rl['combined_cards']} 张（P1 {rl['p1_combined']}）</div>
</div>
<div class="panel"><h2>全部交付 · 一页直达</h2><div class="grid">{links}</div></div>
<div class="note">
  <b>两层并列、不叠加</b>：财报层看季报三色（<code>config/review_rules.json</code>），价格层只看 KDJ 的 J 值（<code>config/market_review_rules.json</code> v2.0.0，行情每日取自 daily-stock-metrics）。
  估值提醒 2.2 为 <b>{esc(v_snap)}</b> 估值快照 + 季报列（随季度刷新）。<b>J 超卖 ≠ 买点</b>；不输出买卖建议、目标价。证据台账 <b>{rl['evidence_count']} 条</b>、<code>verified={rl['verified']}</code>、人工签认 <b>0</b>；
  待办勾选只存本机浏览器，不改证据台账。
</div>
</div><script>
(function(){{
  var KEY={json.dumps(todos_key, ensure_ascii=False)};
  var st={{}};
  try{{ st=JSON.parse(localStorage.getItem(KEY)||'{{}}')||{{}}; }}catch(e){{ st={{}}; }}
  var boxes=Array.prototype.slice.call(document.querySelectorAll('input[data-tid]'));
  function refresh(){{
    boxes.forEach(function(b){{ b.checked=!!(st[b.getAttribute('data-tid')]&&st[b.getAttribute('data-tid')].done)); b.parentNode.classList.toggle('done', b.checked); }});
    var all=0;
    try{{ all=Object.keys(st).filter(function(k){{return st[k]&&st[k].done;}}).length; }}catch(e){{}}
    var el=document.getElementById('todoProg');
    if(el) el.textContent='（本机已勾选 '+all+' 项）';
  }}
  boxes.forEach(function(b){{
    b.addEventListener('change',function(){{
      var id=b.getAttribute('data-tid');
      st[id]=Object.assign({{}}, st[id]||{{}}, {{done:b.checked}});
      try{{ localStorage.setItem(KEY, JSON.stringify(st)); }}catch(e){{}}
      refresh();
    }});
  }});
  refresh();
}})();
</script></body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="")
    ap.add_argument("--date-tag", default="")
    a = ap.parse_args()
    P = periods.resolve(a.period or None, a.date_tag or None)
    d = quarterly_data.load(P)
    out = P.path("entry_html")
    out.write_text(render(d), encoding="utf-8")
    print(f"[entry] {P.period} todos={d['todo_count']} -> {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
