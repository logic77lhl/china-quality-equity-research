# -*- coding: utf-8 -*-
"""生成「观企 · 每日复核简报」静态页：本期交付/每日复核简报.html。

输入：data/company_cards.json、data/notices.json（可选）。
输出：自包含手机可读 HTML 简报（不内嵌图片、不引用外部脚本），幂等（时间只取数据 as_of，不写墙钟 now()）。
边界：只做研究复核，不输出买卖建议、目标价；价格信号偏低 ≠ 买点；价格层与季报层分开；不进偏好分。
"""
from __future__ import annotations

import html
import json
from pathlib import Path

from period import check_stale, load as load_period

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
CARDS = REPO / "data" / "company_cards.json"
NOTICES = REPO / "data" / "notices.json"
OUT = REPO / "本期交付" / "每日复核简报.html"
PERIOD = load_period()


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def price_bucket(c) -> str:
    t = c.get("jtag") or ""
    if "新低" in t or "共振新低" in t:
        return "新低"
    if "超买" in t or "偏高" in t:
        return "偏高"
    if "超卖" in t or "共振超卖" in t:
        return "偏低"
    if "数据不足" in t:
        return "数据不足"
    return "中性"


def brief_summary() -> dict:
    data = json.loads(CARDS.read_text(encoding="utf-8"))
    cs = data["cards"]
    q = {"正常": 0, "留意": 0, "需核查": 0}
    qmap = {"绿": "正常", "黄": "留意", "红": "需核查"}
    for c in cs:
        q[qmap.get(c.get("q3"), "需核查")] = q.get(qmap.get(c.get("q3"), "需核查"), 0) + 1
    p = {"偏低": 0, "新低": 0, "偏高": 0, "中性": 0, "数据不足": 0}
    for c in cs:
        b = price_bucket(c)
        p[b] = p.get(b, 0) + 1
    changed = [c for c in cs if c.get("signal_change") and c.get("signal_change") != "无变化"]
    cold = sorted([c for c in cs if price_bucket(c) in ("偏低", "新低")],
                  key=lambda c: (c.get("d") if c.get("d") is not None else 999))
    reds = [c for c in cs if c.get("q3") == "红"]
    return {"as_of": data.get("price_as_of") or data.get("as_of"), "report": PERIOD["period"],
            "q": q, "p": p, "changed": len(changed), "cold": cold, "reds": reds}


def notice_top(notices_map: dict, code: str, n: int = 2) -> str:
    rows = (notices_map or {}).get(code) or []
    out = []
    for x in rows[:n]:
        out.append(f'<li>{esc(x.get("date"))} <a href="{esc(x.get("url"))}" target="_blank" rel="noopener">{esc(x.get("title"))}</a></li>')
    return ("<ul>" + "".join(out) + "</ul>") if out else '<div class="muted">近期公告索引未加载，可在公司卡片「要验证的事」查看。</div>'


def freshness_banner() -> str:
    fp = REPO / "data" / "refresh_status.json"
    if not fp.exists():
        return ""
    try:
        r = json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return ""
    kcov, ncov = r.get("kline_coverage", 0), r.get("notice_coverage", 0)
    if r.get("kline_stale_vs_price"):
        return (f'<div class="box" style="background:#fff5e0;border-color:#f0d48a;color:#7a4a00">'
                f'<b>数据日期提示：</b>{esc(r.get("note"))}（K 线覆盖 {kcov}/178，公告索引覆盖 {ncov}/178）。</div>')
    return (f'<div class="muted" style="margin-bottom:8px">日 K 截至 {esc(r.get("kline_last_date"))}（覆盖 {kcov}/178）· '
            f'公告索引最新 {esc(r.get("notice_latest_date"))}（覆盖 {ncov}/178）· 与价格日期 {esc(r.get("price_as_of"))} 同步</div>')


def render_html() -> str:
    data = json.loads(CARDS.read_text(encoding="utf-8"))
    s = brief_summary()
    notices = {}
    if NOTICES.exists():
        try:
            notices = json.loads(NOTICES.read_text(encoding="utf-8")).get("items", {})
        except Exception:  # noqa: BLE001
            notices = {}

    cold_rows = []
    for c in s["cold"][:30]:
        dd = c.get("drawdown52") or {}
        if dd.get("off_high_pct") is not None:
            off = f'{dd["off_high_pct"]:.1f}%'
        else:
            off = "—"
            kp = HERE.parent.parent / "data" / "kline" / f'{c["code"]}.json'
            if kp.exists():
                try:
                    kb = json.loads(kp.read_text(encoding="utf-8")).get("bars") or []
                    if len(kb) >= 20:
                        off = f'{(kb[-1][2] / max(r[3] for r in kb[-250:]) - 1) * 100:.1f}%'
                except Exception:
                    pass
        cls = "t-purple" if price_bucket(c) == "新低" else "t-blue"
        cold_rows.append(
            f'<tr><td><b>{esc(c["name"])}</b> <span class="code">{esc(c["code"])}</span></td>'
            f'<td>{esc(c.get("industry"))}</td><td>{esc(c.get("close"))}</td>'
            f'<td>{c.get("d") if c.get("d") is not None else "—"} / {c.get("w") if c.get("w") is not None else "—"} / {c.get("mo") if c.get("mo") is not None else "—"}</td>'
            f'<td>{off}</td><td><span class="tag {cls}">{price_bucket(c)}</span></td></tr>'
        )
    cold_html = ("<table><thead><tr><th>公司</th><th>行业</th><th>收盘</th><th>日/周/月 J</th><th>距高点</th><th>信号</th></tr></thead>"
                 f'<tbody>{"".join(cold_rows)}</tbody></table>') if cold_rows else '<div class="muted">当前无偏低/新低价格信号公司。</div>'

    red_cards = []
    for c in s["reds"]:
        trig = esc(c.get("q3_trigger") or "见季报层触发明细")
        red_cards.append(
            f'<div class="card"><div><b>{esc(c["name"])}</b> <span class="code">{esc(c["code"])}</span> '
            f'<span class="tag t-red">季报需核查</span> <span class="muted">{esc(c.get("industry"))}</span></div>'
            f'<div class="muted" style="margin-top:4px">触发项：{trig}</div>'
            f'<details><summary>近 2 条公开公告（核查线索）</summary>{notice_top(notices, c["code"], 2)}</details></div>'
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>观企 · 每日复核简报（{esc(s["as_of"])}）</title>
<style>
body{{margin:0;background:#f7f9fc;color:#1b2430;font:14px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}}
.wrap{{max-width:960px;margin:0 auto;padding:20px 14px 50px}}
h1{{font-size:22px;margin:4px 0 6px}}h2{{font-size:16px;margin:20px 0 8px}}
.box{{background:#fff;border:1px solid #e5eaf0;border-radius:10px;padding:12px 14px;margin-bottom:12px}}
.card{{background:#fff;border:1px solid #e5eaf0;border-radius:10px;padding:10px 12px;margin-bottom:8px}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:12px 0}}
.stat{{background:#fff;border:1px solid #e5eaf0;border-radius:9px;padding:8px;text-align:center}}
.stat b{{display:block;font-size:20px}}.stat span{{font-size:12px;color:#667585}}
.muted,.code{{color:#667585;font-size:12px}}
.tag{{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11.5px;white-space:nowrap}}
.t-red{{background:#fdecea;color:#b42318}}.t-blue{{background:#e8f0fe;color:#1d5fd6}}.t-purple{{background:#f1e9ff;color:#6b3bb5}}
table{{width:100%;border-collapse:collapse;font-size:12.5px;background:#fff}}
th,td{{text-align:left;padding:7px 6px;border-bottom:1px solid #eef2f6;vertical-align:top}}
a{{color:#1d5fd6;text-decoration:none}}ul{{margin:6px 0 0;padding-left:18px}}
details summary{{cursor:pointer;color:#1d5fd6;font-size:12.5px;margin-top:6px}}
@media(max-width:640px){{.stats{{grid-template-columns:repeat(2,1fr)}}.scroll{{overflow-x:auto}}h1{{font-size:19px}}table{{font-size:11.5px}}th,td{{padding:6px 4px}}}}
</style></head><body><div class="wrap">
<div class="muted">观企 · GUANQI ｜ 公开研究与交接体系</div>
<h1>每日复核简报</h1>
<div class="muted">价格数据截至 {esc(s["as_of"])} ｜ 季报基准 {esc(s["report"])} ｜ 静态快照，随每日交付流水线刷新</div>
<div class="stats">
  <div class="stat"><b>178</b><span>卡片公司</span></div>
  <div class="stat"><b>{s["p"]["偏低"] + s["p"]["新低"]}</b><span>价格偏低/新低</span></div>
  <div class="stat"><b>{s["changed"]}</b><span>信号较上期变化</span></div>
  <div class="stat"><b>{s["q"]["需核查"]}</b><span>季报需核查</span></div>
</div>
{freshness_banner()}
<div class="box" style="background:#f7faff;border-color:#dce8fb">
  季报层（正常 {s["q"]["正常"]} / 留意 {s["q"]["留意"]} / 需核查 {s["q"]["需核查"]}）与价格层（偏低 {s["p"]["偏低"]}、新低 {s["p"]["新低"]}、偏高 {s["p"]["偏高"]}、中性 {s["p"]["中性"]}、数据不足 {s["p"]["数据不足"]}）<b>分开看，不合成一个分数</b>。
  <br><b>边界：</b>只做研究复核，<b>不构成任何投资建议</b>，不输出买卖建议或目标价；价格偏低/新低 ≠ 买点；公告为公开索引，未自动改写正式证据台账。
  <br><b>免责声明：</b>本页为公开财报与行情数据的整理与研究复核记录，不构成任何投资建议、买卖推荐、目标价或收益预测。价格数据截至 {esc(s["as_of"])}，财报期为 {esc(s["report"])}；数据可能存在延迟、缺失或口径差异，请以交易所公告与公司定期报告原文为准。据此操作，风险自担。
</div>
<h2>一、价格偏冷（偏低 / 新低）名单 · 按日 J 从低到高</h2>
<div class="box scroll">{cold_html}</div>
<h2>二、季报需核查（{len(s["reds"])} 家）与最新公告线索</h2>
{"".join(red_cards)}
<div class="box" style="margin-top:16px">
  延伸入口：<a href="../index.html">公司卡片工作台</a> · <a href="AI协作与交接记录.html">谁做过什么（AI 交接记录）</a>
</div>
</div></body></html>
"""


def main() -> None:
    check_stale(PERIOD)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = render_html()
    if not (OUT.exists() and OUT.read_text(encoding="utf-8") == text):
        OUT.write_text(text, encoding="utf-8", newline="\n")
    s = brief_summary()
    print(json.dumps({"out": str(OUT), "bytes": OUT.stat().st_size,
                      "cold": s["p"]["偏低"] + s["p"]["新低"], "changed": s["changed"],
                      "reds": s["q"]["需核查"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
