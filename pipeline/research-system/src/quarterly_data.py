# -*- coding: utf-8 -*-
"""季度交付数据汇总：从本期产线结果拼出「本季变化 + 待办 + 入口页」所需的全部事实。

只读 output/ 与 data/evidence.jsonl，不写任何文件、不触碰证据台账与 verified。
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from . import periods

ROOT = Path(__file__).resolve().parent.parent
WS = ROOT.parent


def _json(p: Path, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def _csv(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with p.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def load(P: periods.PeriodContext | None = None) -> dict:
    P = P or periods.resolve()
    PERIOD, DATE = P.period, P.date_tag
    Q = PERIOD[4:]

    q = _json(P.path("quarterly_json"), {})
    qrows = q.get("rows", [])
    prev = P.meta.get("prev_period", "")
    qprev = _json(ROOT / "output/periodic_review" / f"季报复核-{prev}.json", {}) if prev else {}
    prev_by_code = {r["代码"]: r["季报级别"] for r in qprev.get("rows", [])}

    # 价格层（取缓存与已生成价格复核文件中最新的 as_of；DSM 模式无需改 kline.json）
    mro = ROOT / "output/market_review"
    kc = _json(mro / "cache/kline.json", {})
    cand = [kc.get("as_of", "")]
    cand += [p.name[len("价格层复核-"):-len(".json")] for p in mro.glob("价格层复核-*.json")]
    as_of = max([c for c in cand if c and len(c) == 10], default="")
    pr = _json(mro / f"价格层复核-{as_of}.json", {}) if as_of else {}
    price_rows = pr.get("rows", [])
    price_by_code = {r["代码"]: r for r in price_rows}

    # 较昨日信号变化与新鲜度横幅信息
    new_os = sorted([r for r in price_rows if r.get("change_kind") == "new_os"],
                    key=lambda r: r["日J"] if r.get("日J") is not None else 999)
    exit_os = sorted([r for r in price_rows if r.get("change_kind") == "exit_os"],
                     key=lambda r: r["代码"])
    changes = {
        "new_os": len(new_os), "exit_os": len(exit_os),
        "new_hot": sum(1 for r in price_rows if r.get("change_kind") == "new_hot"),
        "exit_hot": sum(1 for r in price_rows if r.get("change_kind") == "exit_hot"),
        "new_os_top": [{"代码": r["代码"], "名称": r["名称"], "日J": r.get("日J"),
                        "信号变化": r.get("信号变化"), "季报级别": r.get("季报级别")} for r in new_os[:8]],
    }
    st = _json(ROOT / "output/daily_status.json", {}) or {}
    from datetime import date
    expected_n = pr.get("total") or 178
    matched_n = int(st.get("matched") or sum(1 for r in price_rows if r.get("J信号") != "数据不足" or r.get("收盘") is not None))
    age_days = None
    try:
        age_days = (date.today() - date.fromisoformat(as_of)).days if as_of else None
    except ValueError:
        age_days = None
    stale = bool(not as_of or (age_days is not None and age_days > 5) or st.get("fetch_failed"))
    warn = ""
    if st.get("fetch_failed"):
        warn = "本次从 daily-stock-metrics 拉取失败，当前展示上一次成功的价格数据。"
    elif age_days is not None and age_days > 5:
        warn = f"价格数据截至 {as_of}（已 {age_days} 天前），请留意数据源更新是否中断。"
    freshness = {
        "as_of": as_of, "run_at": st.get("run_at", ""), "run_url": st.get("run_url", ""),
        "source": st.get("source") or "daily-stock-metrics",
        "matched": matched_n, "expected": expected_n, "age_days": age_days,
        "stale": stale, "warn": warn,
        "valuation_snapshot": P.cfg.get("valuation_snapshot", "2026-12-24"),
    }

    # 估值仪表盘 2.2 导出 CSV
    vc = _csv(P.path("valuation_csv_out"))
    v_level = Counter(r.get(f"{PERIOD}季报复核", "") for r in vc)
    v_tag = Counter(r.get("中性综合标签", "") for r in vc)

    # 队列 / 增补卡
    queue = _json(P.path("queue"), {})
    adds = _json(P.path("p1_additions"), {})
    ledger = _json(ROOT / "output/periodic_review/review_ledger.json", {})

    # 红灯 = 本期必须回原文核对的待办
    red = [r for r in qrows if r["季报级别"] == "红"]
    yellow = [r for r in qrows if r["季报级别"] == "黄"]
    red.sort(key=lambda r: -(float(r.get("总市值(亿)") or 0)))
    yellow.sort(key=lambda r: -(float(r.get("总市值(亿)") or 0)))

    # 变化：与上期相比的级别迁移
    transitions = Counter()
    worsened = []
    improved = []
    for r in qrows:
        old = prev_by_code.get(r["代码"])
        new = r["季报级别"]
        if old and old != new:
            transitions[f"{old}→{new}"] += 1
            item = {"代码": r["代码"], "名称": r["名称"], "分组": r["分组"], "层级": r["层级"],
                    "旧": old, "新": new, "触发项": r.get("触发项", "")}
            (worsened if {"绿": 0, "黄": 1, "红": 2}[new] > {"绿": 0, "黄": 1, "红": 2}[old] else improved).append(item)
    worsened.sort(key=lambda x: ({"红": 0, "黄": 1}[x["新"]], x["名称"]))

    # 唯一交叉提示：三周期共振超卖 且 季报红
    cross = []
    for r in price_by_code.values():
        if r.get("J信号") == "三周期共振超卖":
            lv = next((x["季报级别"] for x in qrows if x["代码"] == r["代码"]), "")
            if lv == "红":
                cross.append({"代码": r["代码"], "名称": r["名称"], "日J": r.get("日J"),
                              "周J": r.get("周J"), "月J": r.get("月J"), "季报级别": lv,
                              "触发项": next((x["触发项"] for x in qrows if x["代码"] == r["代码"]), "")})
    cross.sort(key=lambda x: (x["日J"] if x["日J"] is not None else 999))

    # 证据红线（只读）
    ev_lines = [x for x in (ROOT / "data/evidence.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()] \
        if (ROOT / "data/evidence.jsonl").exists() else []
    ev = [json.loads(x) for x in ev_lines]
    redlines = {
        "evidence_count": len(ev),
        "verified": sum(1 for x in ev if x.get("status") == "verified"),
        "signoff_exists": (ROOT / "data/evidence_signoff.jsonl").exists(),
        "base_cards": queue.get("total", 146),
        "combined_cards": queue.get("combined_total", 0),
        "p1_combined": (queue.get("by_priority_combined") or {}).get("P1", 0),
    }

    # 待办清单条目（红灯 15 交易日内回原文核对 + 共振交叉提示）
    todos = []
    for r in red:
        st = (ledger.get("companies", {}).get(r["代码"], {}).get("streak_red") or 0)
        todos.append({
            "id": f"red-{PERIOD}-{r['代码']}",
            "kind": "季报红灯回原文核对",
            "code": r["代码"], "name": r["名称"], "group": r["分组"], "layer": r["层级"],
            "reason": r.get("触发项", ""), "action": r.get("建议动作", ""),
            "deadline": P.review_deadline, "streak_red": st,
            "priority": 1,
        })
    for c in cross:
        if not any(t["code"] == c["代码"] for t in todos):
            todos.append({
                "id": f"cross-{PERIOD}-{c['代码']}",
                "kind": "价格×财报交叉优先核对",
                "code": c["代码"], "name": c["名称"], "group": "交叉", "layer": "",
                "reason": f"三周期共振超卖（日J {c['日J']} / 周J {c['周J']} / 月J {c['月J']}）且季报红",
                "action": "15 个交易日内优先回原文核对",
                "deadline": P.review_deadline, "streak_red": 0,
                "priority": 2,
            })

    return {
        "period": PERIOD, "q": Q, "date_tag": DATE, "as_of": as_of,
        "prev_period": prev, "report_date": P.meta.get("report_date", ""),
        "deadline": P.review_deadline, "configured_deadline": P.deadline,
        "trading_days": P.trading_days, "announced": P.meta.get("announced", False),
        "quarterly": {
            "total": q.get("total", len(qrows)),
            "levels": q.get("levels", dict(Counter(r["季报级别"] for r in qrows))),
            "by_group": q.get("by_group", {}),
            "red": red, "yellow": yellow,
            "transitions": dict(transitions), "worsened": worsened, "improved": improved,
        },
        "price": {
            "as_of": as_of, "total": pr.get("total", 0),
            "counts": pr.get("counts", {}), "tags": pr.get("tags", {}),
            "rule_version": pr.get("rule_version", "2.0.0"),
            "cross": cross, "changes": changes,
            "source_label": pr.get("source_label", ""),
        },
        "freshness": freshness,
        "valuation": {
            "total": len(vc), "levels": dict(v_level), "tags": dict(v_tag),
        },
        "additions": {
            "total": adds.get("total", 0), "by_track": adds.get("by_track", {}),
            "by_level": adds.get("by_level", {}),
            "cards_html": P.path("p1_cards_html", n=adds.get("total", 0)).name,
            "cards_md": P.path("p1_cards_md", n=adds.get("total", 0)).name,
        },
        "price_layer_html": f"价格层定期复核-{as_of}.html" if as_of else "",
        "valuation_html": P.path("valuation_out").name,
        "workbench_html": "观企-研究队列工作台.html",
        "redlines": redlines,
        "todos": todos,
        "todo_count": len(todos),
    }
