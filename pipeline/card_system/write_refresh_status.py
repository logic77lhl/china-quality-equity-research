# -*- coding: utf-8 -*-
"""记录 K 线与公告索引本次构建后的真实数据日期与覆盖数，消除「静默用旧数据」。

输出：data/refresh_status.json（幂等：内容未变不重写；不写墙钟时间，只写数据内日期）。
供 build_brief.py 读取并在简报顶部显示「已同步 / 使用上一可用快照（日期滞后于价格日）」提示。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DATA = REPO / "data"
OUT = DATA / "refresh_status.json"


def fmt_yymmdd(s: str) -> str:
    s = str(s or "").strip()
    return f"20{s[:2]}-{s[2:4]}-{s[4:6]}" if len(s) == 6 else s


def main() -> None:
    cards = json.loads((DATA / "company_cards.json").read_text(encoding="utf-8"))
    price_as_of = str(cards.get("price_as_of") or cards.get("as_of") or "")
    kmeta = json.loads((DATA / "price_kline.json").read_text(encoding="utf-8")) if (DATA / "price_kline.json").exists() else {}
    nmeta = json.loads((DATA / "notices.json").read_text(encoding="utf-8")) if (DATA / "notices.json").exists() else {}
    k_last = fmt_yymmdd((kmeta.get("coverage") or {}).get("last_date", ""))
    # 单股抽样复核中位最后日期（防个别股晚于多数股）
    dates = sorted(v.get("last_date", "") for v in (kmeta.get("cards") or {}).values() if v.get("last_date"))
    med_last = fmt_yymmdd(dates[len(dates) // 2]) if dates else k_last
    n_dates = sorted(x.get("date", "") for rows in (nmeta.get("items") or {}).values() for x in rows[:1] if x.get("date"))
    n_last = max(n_dates) if n_dates else ""
    k_cov = (kmeta.get("coverage") or {}).get("with_kline", 0)
    n_cov = (nmeta.get("coverage") or {}).get("with_notices", 0)
    stale_k = bool(med_last and price_as_of and med_last < price_as_of)
    payload = {
        "schema_version": "1.0",
        "price_as_of": price_as_of,
        "kline_coverage": k_cov,
        "kline_last_date": med_last,
        "kline_stale_vs_price": stale_k,
        "notice_coverage": n_cov,
        "notice_latest_date": n_last,
        "note": ("K 线最新交易日与价格日期一致" if not stale_k else
                 f"K 线最新交易日 {med_last} 落后于价格日期 {price_as_of}，当前展示上一可用快照，下次构建自动重试"),
        "boundary": "仅记录数据新鲜度状态；快照落后不阻断流水线，但必须显式披露，不静默使用旧数据。",
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if not (OUT.exists() and OUT.read_text(encoding="utf-8") == text):
        OUT.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
