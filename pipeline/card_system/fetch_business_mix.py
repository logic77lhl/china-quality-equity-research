# -*- coding: utf-8 -*-
"""抓取 178 家公司 2025 年报「主营构成」（分产品 / 分行业 / 分地区），产出 data/business_mix.json。

数据源：东方财富 F10 主营构成 RPT_F10_FN_MAINOP（公开财报口径，S1 级）。
纯标准库，仅手工刷新时运行；CI 每日流水线直接读取已提交的 JSON，不联网抓本接口。
口径：默认 2025-12-31 年报；若缺失则回退 2024-12-31 并在卡片内标注实际报告期。
      剔除「其中:」类子项与空值，按收入占比降序保留前 4 项；金额单位亿元，占比/毛利率单位 %。
      缺失项留空并显示「—」，不当 0；不输出买卖建议、目标价；不修改证据台账与偏好分。
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
CARDS = REPO / "data" / "company_cards.json"
OUT = REPO / "data" / "business_mix.json"

API = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
REF = "https://emweb.securities.eastmoney.com/"
DATES = ("2025-12-31", "2024-12-31")
TYPE_MAP = {"2": "products", "1": "industries", "3": "regions"}


def suffix(code: str) -> str:
    if code.startswith(("60", "68")):
        return "SH"
    if code.startswith(("00", "30")):
        return "SZ"
    if code.startswith(("8", "92", "43", "83", "87")):
        return "BJ"
    return "SH"


def query(secucode: str, date: str) -> list[dict]:
    filt = f'(SECUCODE="{secucode}")(REPORT_DATE=\'{date}\')'
    q = urllib.parse.urlencode({
        "reportName": "RPT_F10_FN_MAINOP", "columns": "ALL", "filter": filt,
        "pageSize": 100, "pageNumber": 1, "source": "HSF10", "client": "PC",
    })
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(API + "?" + q, headers={"User-Agent": UA, "Referer": REF})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.loads(r.read().decode("utf-8"))
            return (d.get("result") or {}).get("data") or []
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.6 * (attempt + 1))
    print(f"WARN {secucode} {date}: {type(last).__name__} {str(last)[:80]}")
    return []


def clean(rows: list[dict], kind: str) -> list[dict]:
    items = []
    for r in rows:
        if r.get("MAINOP_TYPE") != kind:
            continue
        name = (r.get("ITEM_NAME") or "").strip()
        income, ratio = r.get("MAIN_BUSINESS_INCOME"), r.get("MBI_RATIO")
        # 剔除「其中:」子项与公司内部抵减/抵销行（非实际营收来源）
        if not name or "其中" in name or any(w in name for w in ("抵减", "抵销", "抵消")) or income is None or ratio is None:
            continue
        gpm = r.get("GROSS_RPOFIT_RATIO")
        items.append({
            "name": name,
            "revenue_yi": round(float(income) / 1e8, 2),
            "ratio": round(float(ratio) * 100, 2),
            "gpm": round(float(gpm) * 100, 2) if gpm is not None else None,
        })
    items.sort(key=lambda x: (-x["ratio"], -x["revenue_yi"]))
    return items[:4]


def one(code: str, name: str) -> tuple[str, dict]:
    secucode = f"{code}.{suffix(code)}"
    for date in DATES:
        rows = query(secucode, date)
        if not rows:
            continue
        out = {"name": name, "report_date": date, "report_label": date[:4] + "年报"}
        for kind, key in TYPE_MAP.items():
            out[key] = clean(rows, kind)
        if out["products"] or out["industries"] or out["regions"]:
            return code, out
    return code, {"name": name, "report_date": None, "report_label": None,
                  "products": [], "industries": [], "regions": []}


def main() -> None:
    data = json.loads(CARDS.read_text(encoding="utf-8"))
    cards = [(c["code"], c["name"]) for c in data["cards"]]
    result = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(one, code, name): code for code, name in cards}
        for fut in as_completed(futs):
            code, rec = fut.result()
            result[code] = rec
    # 按总单顺序排列
    ordered = {code: result[code] for code, _ in cards}
    with_prod = sum(1 for v in ordered.values() if v["products"])
    with_ind = sum(1 for v in ordered.values() if v["industries"])
    with_reg = sum(1 for v in ordered.values() if v["regions"])
    y2025 = sum(1 for v in ordered.values() if v["report_date"] == "2025-12-31")
    payload = {
        "schema_version": "1.0",
        "source": "东方财富 F10 主营构成（RPT_F10_FN_MAINOP，公开财报口径）",
        "report_date": "2025-12-31",
        "report_label": "2025年报",
        "as_of": time.strftime("%Y-%m-%d"),
        "coverage": {
            "total": len(cards), "with_products": with_prod,
            "with_industries": with_ind, "with_regions": with_reg,
            "report_2025": y2025,
        },
        "boundary": "仅作研究信息，不构成买卖建议、目标价；缺失显示「—」，不当 0；未进入观企偏好分。",
        "cards": ordered,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
                   encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(OUT), "bytes": OUT.stat().st_size, **payload["coverage"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
