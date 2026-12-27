# -*- coding: utf-8 -*-
"""抓取 178 家公司近 250 根日 K，产出 data/price_kline.json（供卡片「技术面」标签页使用）。

数据源：腾讯证券前复权日线 web.ifzq.gtimg.cn/appstock/app/fqkline/get（与 DSM 计算 KDJ-J 同口径）；
        北交所 4 家腾讯历史不足，回退新浪日线（不复权，卡内标注 source=sina）。
纯标准库，仅手工刷新时运行；CI 直接读已提交的 JSON，不联网抓本接口。
每根 K 线格式：[YYMMDD, open, close, high, low, volume]，价格保留 2 位、成交量保留整数。
边界：红涨绿跌（A 股习惯），与季报三色分开看；仅作研究信息，不输出买卖建议、目标价；不进偏好分。
"""
from __future__ import annotations

import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
CARDS = REPO / "data" / "company_cards.json"
OUT = REPO / "data" / "price_kline.json"
BARS = 250
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def prefix(code: str) -> str:
    if code.startswith(("60", "68")):
        return "sh"
    if code.startswith(("00", "30")):
        return "sz"
    return "bj"


def get(url: str, referer: str) -> bytes:
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": referer})
            with urllib.request.urlopen(req, timeout=18) as r:
                return r.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"GET failed: {last}")


def tencent(code: str) -> list[list]:
    sym = prefix(code) + code
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={sym},day,,,{BARS},qfq"
    d = json.loads(get(url, "https://gu.qq.com/").decode("utf-8"))
    obj = (d.get("data") or {}).get(sym) or {}
    raw = obj.get("qfqday") or obj.get("day") or []
    return [[r[0][2:].replace("-", ""), round(float(r[1]), 2), round(float(r[2]), 2),
             round(float(r[3]), 2), round(float(r[4]), 2), round(float(r[5]))] for r in raw if len(r) >= 6]


def sina(code: str) -> list[list]:
    sym = prefix(code) + code
    url = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           f"CN_MarketData.getKLineData?symbol={sym}&scale=240&ma=no&datalen={BARS}")
    rows = json.loads(get(url, "https://finance.sina.com.cn/").decode("utf-8"))
    return [[r["day"][2:].replace("-", ""), round(float(r["open"]), 2), round(float(r["close"]), 2),
             round(float(r["high"]), 2), round(float(r["low"]), 2), round(float(r["volume"]))] for r in rows]


def one(code: str, name: str) -> tuple[str, dict]:
    try:
        rows = tencent(code)
        if len(rows) >= 20:
            return code, {"name": name, "source": "tencent_qfq", "bars": rows[-BARS:]}
    except Exception:  # noqa: BLE001
        pass
    try:
        rows = sina(code)
        if len(rows) >= 20:
            return code, {"name": name, "source": "sina", "bars": rows[-BARS:]}
    except Exception as exc:  # noqa: BLE001
        print(f"WARN {code} {name}: {type(exc).__name__} {str(exc)[:80]}")
    return code, {"name": name, "source": "none", "bars": []}


def main() -> None:
    data = json.loads(CARDS.read_text(encoding="utf-8"))
    cards = [(c["code"], c["name"]) for c in data["cards"]]
    result = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(one, code, name): code for code, name in cards}
        for fut in as_completed(futs):
            code, rec = fut.result()
            result[code] = rec
    ordered = {code: result[code] for code, _ in cards}
    lens = [len(v["bars"]) for v in ordered.values()]
    payload = {
        "schema_version": "1.0",
        "source": "腾讯证券前复权日K（qfqday，与 DSM KDJ 同口径）；北交所回退新浪日K（不复权）",
        "as_of": time.strftime("%Y-%m-%d"),
        "bars_limit": BARS,
        "coverage": {
            "total": len(cards), "with_kline": sum(1 for x in lens if x >= 20),
            "tencent_qfq": sum(1 for v in ordered.values() if v["source"] == "tencent_qfq"),
            "sina": sum(1 for v in ordered.values() if v["source"] == "sina"),
            "min_bars": min(lens), "max_bars": max(lens),
            "last_date": max((v["bars"][-1][0] for v in ordered.values() if v["bars"]), default=""),
        },
        "boundary": "K线红涨绿跌（A股习惯），与季报三色分开看；价格信号来自 DSM 规则 v2.0.0（KDJ 9,3,3，min_bars=120）；仅作研究信息，不输出买卖建议、目标价；未进入观企偏好分。",
        "cards": ordered,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
                   encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(OUT), "bytes": OUT.stat().st_size, **payload["coverage"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
