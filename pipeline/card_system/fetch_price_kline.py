# -*- coding: utf-8 -*-
"""抓取 178 家公司长期前复权日 K 与 KDJ-J 序列，按单股文件落盘（供卡片「技术面」按需加载）。

数据源：新浪日线 getKLineData（datalen=2700，覆盖约 2016 年以来，北交所同覆盖）
      + 新浪复权因子 qfq.js（乘法因子 f，前复权价 = 原始价 / f；按日期取最新一条 d <= 交易日的因子）。
      乘法前复权在除息日收益率连续、不会出现减法前复权早期的负价格；178 家统一口径。
产物：
  - data/kline/<code>.json  单股完整前复权日线与逐日 J 序列（前端只在打开「技术面」时 fetch 对应文件）
  - data/price_kline.json   轻量清单（schema 2.0：覆盖统计、时间范围、来源与边界说明，不含 bars）
纯标准库，仅手工刷新时运行；CI 直接读已提交文件，不联网抓行情接口。
K 线行格式：[YYMMDD, open, close, high, low, volume]；J 数组与 bars 逐根对齐。
边界：红涨绿跌（A股习惯），与季报三色分开看；仅作研究信息，不输出买卖建议、目标价；不进偏好分。
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
CARDS = REPO / "data" / "company_cards.json"
MANIFEST = REPO / "data" / "price_kline.json"
KDIR = REPO / "data" / "kline"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
SINA_DATALEN = 2700


def prefix(code: str) -> str:
    if code.startswith(("60", "68")):
        return "sh"
    if code.startswith(("00", "30")):
        return "sz"
    return "bj"


def get_text(url: str) -> str:
    last = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"})
            with urllib.request.urlopen(req, timeout=25) as r:
                body = r.read().decode("utf-8", errors="strict")
            if body.strip():
                return body
            last = RuntimeError("empty body")
        except Exception as exc:  # noqa: BLE001
            last = exc
        time.sleep(0.6 * (attempt + 1))
    raise RuntimeError(f"GET failed: {last}")


def fetch_qfq_bars(code: str) -> list[list]:
    sym = prefix(code) + code
    url_bars = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
                f"CN_MarketData.getKLineData?symbol={sym}&scale=240&ma=no&datalen={SINA_DATALEN}")
    raw = json.loads(get_text(url_bars))
    time.sleep(0.12)
    url_fac = f"https://finance.sina.com.cn/realstock/company/{sym}/qfq.js"
    txt = get_text(url_fac)
    m = re.search(r"\{.*\}", txt, re.S)
    fac = sorted(
        [(x["d"].replace("-", ""), float(x["f"])) for x in json.loads(m.group(0))["data"]],
        key=lambda x: x[0], reverse=True,
    )  # newest first
    out = []
    for r in raw:
        d8 = r["day"].replace("-", "")
        # fac 从新到旧排序：第一条 d <= 交易日的记录即为当期有效因子
        f = next((fv for dt, fv in fac if d8 >= dt), fac[-1][1])
        out.append([
            d8[2:],
            round(float(r["open"]) / f, 2),
            round(float(r["close"]) / f, 2),
            round(float(r["high"]) / f, 2),
            round(float(r["low"]) / f, 2),
            round(float(r["volume"])),
        ])
    return out


def kdj_j_series(bars: list[list], n: int = 9, m1: int = 3, m2: int = 3) -> list:
    """与 market_review.py::kdj_j 同式：窗口不足 9 根用已有根数，平盘 RSV=50，EMA alpha=1/3,1/3。"""
    k = d = None
    a1, a2 = 1.0 / m1, 1.0 / m2
    out = []
    for i, b in enumerate(bars):
        w = bars[max(0, i - n + 1):i + 1]
        lo = min(x[4] for x in w)
        hi = max(x[3] for x in w)
        rsv = 50.0 if hi == lo else (b[2] - lo) / (hi - lo) * 100.0
        k = rsv if k is None else a1 * rsv + (1 - a1) * k
        d = k if d is None else a2 * k + (1 - a2) * d
        out.append(round(3 * k - 2 * d, 2))
    return out


def one(code: str, name: str) -> tuple[str, dict, dict]:
    bars = fetch_qfq_bars(code)
    j = kdj_j_series(bars) if bars else []
    rec = {
        "schema_version": "2.0",
        "code": code,
        "name": name,
        "source": "sina_qfq",
        "bars": bars,
        "j": j,
    }
    meta = {
        "name": name, "source": "sina_qfq", "bars": len(bars),
        "first_date": bars[0][0] if bars else "",
        "last_date": bars[-1][0] if bars else "",
        "j_last": j[-1] if j else None,
    }
    return code, meta, rec


def main() -> int:
    KDIR.mkdir(parents=True, exist_ok=True)
    cards = [(c["code"], c["name"], c.get("d")) for c in json.loads(CARDS.read_text(encoding="utf-8"))["cards"]]
    old_manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    old_cards = (old_manifest or {}).get("cards", {}) or {}
    fetched: dict[str, tuple] = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(one, code, name): code for code, name, _ in cards}
        for fut in as_completed(futs):
            code = futs[fut]
            try:
                c2, meta, rec = fut.result()
                fetched[c2] = (meta, rec)
            except Exception as exc:  # noqa: BLE001
                print(f"WARN fetch fail {code}: {type(exc).__name__} {str(exc)[:60]}")
    # 失败补一轮串行重试
    for code, name, _ in cards:
        if code not in fetched:
            try:
                _, meta, rec = one(code, name)
                fetched[code] = (meta, rec)
                print(f"retry OK {code}")
            except Exception as exc:  # noqa: BLE001
                print(f"retry FAIL {code}: {exc}")

    metas = {}
    import sys as _sys
    for code, name, _ in cards:
        fp = KDIR / f"{code}.json"
        old_meta = old_cards.get(code) or {}
        fm = fetched.get(code)
        use_rec, use_meta = None, None
        if fm:
            meta, rec = fm
            bars = rec.get("bars") or []
            ok = len(bars) >= 20
            if ok and old_meta.get("last_date") and bars[-1][0] < old_meta["last_date"]:
                ok = False  # 新数据日期反而更旧，拒绝覆盖
            if ok:
                use_rec, use_meta = rec, meta
        if use_rec is None and fp.is_file():
            old_rec = json.loads(fp.read_text(encoding="utf-8"))
            use_rec = old_rec
            bars = old_rec.get("bars") or []
            use_meta = {**old_meta, "name": name, "bars": len(bars),
                        "first_date": bars[0][0] if bars else "",
                        "last_date": bars[-1][0] if bars else ""}
        if use_rec is not None:
            text = json.dumps(use_rec, ensure_ascii=False, separators=(",", ":")) + "\n"
            if not (fp.exists() and fp.read_text(encoding="utf-8") == text):
                fp.write_text(text, encoding="utf-8", newline="\n")
            metas[code] = use_meta

    lens = [v["bars"] for v in metas.values()]
    with_kline = sum(1 for x in lens if x >= 20)
    manifest = {
        "schema_version": "2.0",
        "dir": "data/kline/",
        "source": "新浪前复权日K（新浪日线 getKLineData + qfq.js 乘法复权因子换算，178 家统一口径，含北交所）",
        "as_of": time.strftime("%Y-%m-%d") if with_kline >= 170 else old_manifest.get("as_of", ""),
        "bars_per_stock": "约 2016 年以来全部日线（受 datalen=2700 与上市日期限制）",
        "coverage": {
            "total": len(cards),
            "with_kline": with_kline,
            "sina_qfq": sum(1 for v in metas.values() if v["source"] == "sina_qfq"),
            "min_bars": min(lens) if lens else 0,
            "max_bars": max(lens) if lens else 0,
            "median_bars": sorted(lens)[len(lens) // 2] if lens else 0,
            "last_date": max((v.get("last_date", "") for v in metas.values()), default=""),
        },
        "boundary": "K线红涨绿跌（A股习惯），与季报三色分开看；均线与 J 曲线基于前复权日K自算（KDJ 9,3,3 日J序列），卡片日/周/月信号按 DSM 规则 v2.0.0（min_bars=120）计算；仅作研究信息，不输出买卖建议、目标价；未进入观企偏好分。",
        "cards": metas,
    }
    mtext = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")) + "\n"
    if not (MANIFEST.exists() and MANIFEST.read_text(encoding="utf-8") == mtext):
        MANIFEST.write_text(mtext, encoding="utf-8", newline="\n")
    print(json.dumps({"manifest_bytes": MANIFEST.stat().st_size, **manifest["coverage"]}, ensure_ascii=False))
    return 0 if with_kline >= 170 else 2


if __name__ == "__main__":
    raise SystemExit(main())
