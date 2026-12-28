# -*- coding: utf-8 -*-
"""抓取 178 家公司近期公开公告索引（标题/日期/分类/公开网页链接），供卡片「要验证的事」展示核查线索。

数据源：东方财富公告列表公开接口 np-anotice-stock.eastmoney.com/api/security/ann（仅取元数据，不下载 PDF、不把 PDF 入库）。
链接指向东方财富公告详情公开网页（页内可查看交易所 PDF 原文）。
产物：data/notices.json（schema 1.0）。
韧性：单家失败时保留旧文件中的既有公告条目；整体有效家数 < 170 时返回非零退出码，供 CI 护栏回滚旧文件。
边界：仅公开公告索引，不是正式证据台账（evidence.jsonl 仍固定 10 行 verified=0）；不输出买卖建议、目标价；不进偏好分。
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
CARDS = REPO / "data" / "company_cards.json"
OUT = REPO / "data" / "notices.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
API = ("https://np-anotice-stock.eastmoney.com/api/security/ann"
       "?sr=-1&page_size=12&page_index=1&ann_type=A&client_source=web&stock_list=")


def classify(text: str) -> str:
    if re.search(r"分红|分配|派息|权益分派", text):
        return "分红"
    if "回购" in text:
        return "回购"
    if re.search(r"减持|增持|持股变动|股东权益变动", text):
        return "股东变动"
    if re.search(r"季度报告|年度报告|半年度报告|业绩预告|业绩快报|业绩说明会|调研", text):
        return "业绩与调研"
    if re.search(r"诉讼|处罚|立案|警示|问询|监管|质押|冻结|违规|终止|担保逾期", text):
        return "风险关注"
    return "其他"


def clean_title(title: str) -> str:
    t = (title or "").strip()
    # 去掉「吉比特:」这类短简称前缀，减少重复噪音
    m = re.match(r"^[^:：]{2,8}[:：](.+)$", t)
    return m.group(1).strip() if m else t


def fetch_one(code: str) -> list[dict]:
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(API + code, headers={"User-Agent": UA, "Referer": "https://data.eastmoney.com/"})
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read().decode("utf-8"))
            rows = (d.get("data") or {}).get("list") or []
            out = []
            for x in rows:
                art = x.get("art_code")
                dt = (x.get("notice_date") or "")[:10]
                if not art or not dt:
                    continue
                cols = x.get("columns") or []
                cat = cols[0].get("column_name", "") if cols and isinstance(cols[0], dict) else ""
                title = clean_title(x.get("title", ""))
                out.append({
                    "date": dt,
                    "title": title,
                    "cat": cat or classify(title),
                    "kind": classify(title + " " + cat),
                    "url": f"https://data.eastmoney.com/notices/detail/{code}/{art}.html",
                })
                if len(out) >= 8:
                    break
            return out
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"{code} fetch failed: {last}")


def main() -> int:
    cards = [(c["code"], c["name"]) for c in json.loads(CARDS.read_text(encoding="utf-8"))["cards"]]
    old = {}
    if OUT.exists():
        try:
            old = (json.loads(OUT.read_text(encoding="utf-8")) or {}).get("items", {}) or {}
        except Exception:  # noqa: BLE001
            old = {}
    items: dict[str, list] = {}
    fresh = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_one, code): code for code, _ in cards}
        for fut in as_completed(futs):
            code = futs[fut]
            try:
                rows = fut.result()
                if rows:
                    items[code] = rows
                    fresh += 1
                elif old.get(code):
                    items[code] = old[code]
            except Exception:  # noqa: BLE001
                if old.get(code):
                    items[code] = old[code]
    ordered = {code: items[code] for code, _ in cards if code in items}
    with_notices = sum(1 for rows in ordered.values() if rows)
    payload = {
        "schema_version": "1.0",
        "source": "东方财富公告公开索引（交易所披露公告标题与日期，链接指向公开详情页）",
        "as_of": time.strftime("%Y-%m-%d"),
        "coverage": {"total": len(cards), "with_notices": with_notices, "fresh_today": fresh,
                     "total_items": sum(len(v) for v in ordered.values())},
        "boundary": "公开公告索引仅供核查线索，未逐条核对 PDF 原文、未进入正式证据台账（evidence.jsonl 仍为 10 行 verified=0）；不输出买卖建议或目标价；未进入观企偏好分。",
        "items": ordered,
    }
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    if OUT.exists() and OUT.read_text(encoding="utf-8") == text:
        pass  # 内容无变化不重写（保持幂等）
    else:
        OUT.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(OUT), "bytes": OUT.stat().st_size, **payload["coverage"]}, ensure_ascii=False))
    return 0 if with_notices >= 170 else 2


if __name__ == "__main__":
    sys.exit(main())
