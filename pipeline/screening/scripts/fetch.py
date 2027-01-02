#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观企全市场初筛 · 抓取层（纯标准库 + 公开接口，需联网）。

只负责把「新一年」的数据抓回来写进 data/ 紧凑快照；口径计算在 screen.py，渲染在 build_page.py。

数据源（均为公开网页接口，不改口径）：
  A 股年度 / 中期 / 季报    东方财富 datacenter-web RPT_LICO_FN_CPD
  A 股现价                  新浪 hq.sinajs.cn（GBK）
  A 股年末不复权收盘价      腾讯 web.ifzq.gtimg.cn fqkline（bfq）
  港股 5 年年度指标         东方财富 RPT_HKF10_FN_MAININDICATOR
  美股                      见 README：体量大、字段多，快照更新需手工（fetch_us 未内置）

典型用法（每年 5 月，年报披露完）：
  python fetch.py --market a --year 2026          # 抓 2026 年报 + 2026 中期 + 最新季报 + 现价 + 年末价
  python fetch.py --market hk --year 2026
  python run.py                                    # 抓取后自动重算 + 渲染
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

EM = "https://datacenter-web.eastmoney.com/api/data/v1/get"
A_COLS = ("SECURITY_CODE,SECURITY_NAME_ABBR,REPORTDATE,WEIGHTAVG_ROE,PARENT_NETPROFIT,"
          "BASIC_EPS,MGJYXJJE,ASSIGNDSCRPT,ZXGXL,PUBLISHNAME,TRADE_MARKET")
HK_COLS = ("SECUCODE,SECURITY_NAME_ABBR,REPORT_DATE,REPORT_TYPE,ROE_YEARLY,HOLDER_PROFIT,"
           "NETCASH_OPERATE,DIVI_RATIO,TOTAL_MARKET_CAP,DIVIDEND_RATE,BASIC_EPS,BPS,ORG_TYPE,HOLDER_PROFIT_YOY")


# ---------------------------------------------------------------- HTTP
def _get(url, headers=None, tries=3, timeout=40):
    hdr = {"User-Agent": "Mozilla/5.0"}
    if headers:
        hdr.update(headers)
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5)
    raise RuntimeError(f"fetch fail: {url[:120]} -> {last}")


def _get_text(url, headers=None, tries=3, timeout=25):
    hdr = {"User-Agent": "Mozilla/5.0"}
    if headers:
        hdr.update(headers)
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            time.sleep(1.2)
    return b""


def em_pages(report, columns, filt, page_size=500, sleep=0.15):
    rows, page = [], 1
    while True:
        url = (f"{EM}?reportName={report}&columns={urllib.parse.quote(columns)}"
               f"&pageNumber={page}&pageSize={page_size}&filter={urllib.parse.quote(filt)}")
        d = _get(url)
        r = d.get("result")
        if not r or not r.get("data"):
            break
        rows += r["data"]
        if page >= (r.get("pages") or 1):
            break
        page += 1
        if page % 3 == 0:
            time.sleep(sleep)
    return rows


def _write_gz(obj, path):
    with gzip.open(str(path), "wt", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def _read_gz(path):
    with gzip.open(str(path), "rt", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- A 股
def fetch_a_annual(year):
    rows = em_pages("RPT_LICO_FN_CPD", A_COLS, f"(REPORTDATE='{year}-12-31')")
    seen, out = set(), []
    for x in rows:
        c = x.get("SECURITY_CODE")
        if not c or c in seen:
            continue
        seen.add(c)
        out.append([c, (x.get("SECURITY_NAME_ABBR") or "")[:12], x.get("TRADE_MARKET"),
                    x.get("WEIGHTAVG_ROE"), x.get("BASIC_EPS"), x.get("MGJYXJJE"),
                    (x.get("ASSIGNDSCRPT") or "")[:60], x.get("PUBLISHNAME")])
    return out


def fetch_a_interim(year):
    rows = em_pages("RPT_LICO_FN_CPD", "SECURITY_CODE,ASSIGNDSCRPT", f"(REPORTDATE='{year}-06-30')")
    seen, out = set(), []
    for x in rows:
        c = x.get("SECURITY_CODE")
        if not c or c in seen:
            continue
        seen.add(c)
        out.append([c, (x.get("ASSIGNDSCRPT") or "")[:60]])
    return out


def fetch_a_quarter(date_str):
    """date_str: '2026-09-30' -> {code: SJLTZ}"""
    rows = em_pages("RPT_LICO_FN_CPD", "SECURITY_CODE,SJLTZ", f"(REPORTDATE='{date_str}')")
    return {x["SECURITY_CODE"]: x.get("SJLTZ") for x in rows if x.get("SECURITY_CODE")}


def _prefix(c):
    if c.startswith("6"):
        return "sh" + c
    if c.startswith(("0", "3")):
        return "sz" + c
    return "bj" + c


def fetch_a_price():
    ann = _read_gz(DATA / "a_annual.json.gz")
    last = str(max(int(y) for y in ann))
    codes = [r[0] for r in ann[last]]
    px = {}
    for i in range(0, len(codes), 400):
        batch = [_prefix(c) for c in codes[i:i + 400]]
        url = "https://hq.sinajs.cn/list=" + ",".join(batch)
        txt = _get_text(url, headers={"Referer": "https://finance.sina.com.cn"}).decode("gbk", "ignore")
        for line in txt.splitlines():
            if not line.startswith("var hq_str_"):
                continue
            head, _, rest = line.partition("=")
            sym = head.replace("var hq_str_", "").strip()
            vals = rest.strip('";').split(",")
            if len(vals) > 3:
                try:
                    px[sym[2:]] = float(vals[3]) or float(vals[2])
                except Exception:  # noqa: BLE001
                    pass
        time.sleep(0.3)
    return px


def _sym(code):
    if code.startswith("6"):
        return "sh" + code
    if code.startswith(("0", "2", "3")):
        return "sz" + code
    return "bj" + code


def fetch_year_end_px(code, y):
    """某年 12-31 不复权收盘价（腾讯 K 线 bfq）"""
    u = (f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?"
         f"param={_sym(code)},day,{y}-12-15,{y}-12-31,10,bfq")
    try:
        d = _get(u, tries=2, timeout=20)
        kl = ((d.get("data") or {}).get(_sym(code)) or {}).get("day") or []
        if kl:
            return float(kl[-1][2])
    except Exception:  # noqa: BLE001
        pass
    try:
        secid = ("1." if code[0] in "69" else "0.") + code
        u2 = (f"https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}&klt=101&fqt=0"
              f"&beg={y}1215&end={y}1231&fields1=f1&fields2=f51,f53")
        d = _get(u2, tries=2, timeout=20)
        kl = (d.get("data") or {}).get("klines") or []
        if kl:
            return float(kl[-1].split(",")[1])
    except Exception:  # noqa: BLE001
        pass
    return None


def refresh_a(meta, rules, log=print):
    """把 meta.latest_annual_year 对应的最新一年抓到 data/ 快照里（已存在则跳过）。"""
    year = int(meta["latest_annual_year"])
    ann = _read_gz(DATA / "a_annual.json.gz")
    if str(year) not in ann or len(ann[str(year)]) < 1000:
        ann[str(year)] = fetch_a_annual(year)
        log(f"a_annual {year}: {len(ann[str(year)])} 行")
    # 上一年的（对比用）保留；删掉比最新年更早的（滚动窗口只要 5 年，历史保留 2000 起）
    _write_gz(ann, DATA / "a_annual.json.gz")

    itr = _read_gz(DATA / "a_interim.json.gz")
    if str(year) not in itr:
        itr[str(year)] = fetch_a_interim(year)
        log(f"a_interim {year}: {len(itr[str(year)])} 行")
        _write_gz(itr, DATA / "a_interim.json.gz")

    q = meta.get("latest_quarter_hint") or f"{year}Q3"
    qdate = {"Q1": "03-31", "Q2": "06-30", "Q3": "09-30", "Q4": "12-31"}[q[-2:]]
    qfile = DATA / f"a_q3_{q[:4]}.json.gz"
    if not qfile.exists():
        d = fetch_a_quarter(f"{q[:4]}-{qdate}")
        _write_gz(d, qfile)
        log(f"a_quarter {q}: {len(d)} 行")

    px = fetch_a_price()
    with io.open(str(DATA / "a_price.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(px, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    log(f"a_price: {len(px)} 条")

    # 最新窗口候选的年末价（缺则补）
    import screen
    annual, interim = screen.load_annual(), screen.load_interim()
    hp = json.load(io.open(str(DATA / "a_hist_px.json"), encoding="utf-8"))
    need = []
    for T in range(rules["history"]["first_window_end"], rules["history"]["last_window_end"] + 1):
        for c in screen.roll_candidates(T, annual, interim, rules):
            if not hp.get(f"{c}@{T}"):
                need.append((c, T))
    for c, T in need:
        v = fetch_year_end_px(c, T)
        if v:
            hp[f"{c}@{T}"] = v
    with io.open(str(DATA / "a_hist_px.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(hp, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    log(f"a_hist_px: +{len(need)} 待补，总 {len(hp)}")


# ---------------------------------------------------------------- 港股
def fetch_hk_annual(year):
    rows = em_pages("RPT_HKF10_FN_MAININDICATOR", HK_COLS, f"(REPORT_DATE='{year}-12-31')")
    out = []
    for x in rows:
        out.append([x.get("SECUCODE"), (x.get("SECURITY_NAME_ABBR") or "")[:24], x.get("REPORT_TYPE"),
                    x.get("ROE_YEARLY"), x.get("HOLDER_PROFIT"), x.get("NETCASH_OPERATE"),
                    x.get("DIVI_RATIO"), x.get("TOTAL_MARKET_CAP"), x.get("DIVIDEND_RATE"),
                    x.get("BASIC_EPS"), x.get("BPS"), x.get("ORG_TYPE"), x.get("HOLDER_PROFIT_YOY")])
    return out


def refresh_hk(meta, rules, log=print):
    year = int(meta["latest_annual_year"])
    hk = _read_gz(DATA / "hk_annual.json.gz")
    if str(year) not in hk:
        hk[str(year)] = fetch_hk_annual(year)
        _write_gz(hk, DATA / "hk_annual.json.gz")
        log(f"hk_annual {year}: {len(hk[str(year)])} 行")


# ---------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--market", default="a", choices=["a", "hk"])
    ap.add_argument("--year", type=int, default=None, help="要抓的年报年份（默认 meta.latest_annual_year）")
    args = ap.parse_args()
    meta = json.load(io.open(str(DATA / "meta.json"), encoding="utf-8"))
    rules = json.load(io.open(str(ROOT / "config" / "rules.json"), encoding="utf-8"))
    if args.market == "a":
        refresh_a(meta, rules)
    else:
        refresh_hk(meta, rules)


if __name__ == "__main__":
    main()
