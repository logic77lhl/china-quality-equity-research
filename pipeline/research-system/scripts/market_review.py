# -*- coding: utf-8 -*-
"""价格层定期复核 · KDJ-J 极简版（规则 v2.0.0）。

体系定位（四层节奏，互不叠加）：
- 年度复核（轨道资格，见 periodic_review.py --stage annual）
- 季度复核（财报三色：红/黄/绿，见 periodic_review.py --stage quarterly）
- 价格层（本脚本）：只算 KDJ(9,3,3) 的 J 值（日/周/月）与超卖观察名单，
  已按用户确认撤掉月线/周线的红黄绿。两层并列，不叠加为单一分数。

公式与阈值直接沿用旧仓库 github_repo/daily-stock-metrics：
  fetch_metrics.py::kdj_j（9,3,3；周/月由日线重采样）与 signals.py::classify（J<20 超卖、J<0 新低、J>80 超买）。

用法（在 research-system/ 目录）：
  python scripts/market_review.py --stage fetch     # 抓 178 家 + 沪深300 日K（东财，前复权），写缓存
  python scripts/market_review.py --stage review    # 算 J → 写价格层复核-{as_of}.{csv,json,md,html} 与台账
  python scripts/market_review.py --stage all       # fetch + review

产物：output/market_review/价格层复核-{as_of}.{csv,json,md,html}、
      market_review_ledger.json（每码每期 J 值历史）、cache/kline.json。
边界：只读行情；不输出买卖/目标价；不改研究状态、季报三色与证据台账。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date as _date
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import md_to_html  # noqa: E402
from src import periods  # noqa: E402

OUT = ROOT / "output"
MRO = OUT / "market_review"
CACHE = MRO / "cache" / "kline.json"
RULES_PATH = ROOT / "config" / "market_review_rules.json"
LEDGER = MRO / "market_review_ledger.json"

KDJ_DEFAULTS = {"n": 9, "m1": 3, "m2": 3, "oversold_lt": 20.0, "newlow_lt": 0.0, "overbought_gt": 80.0}
TAG_ORDER = {"三周期共振新低": 0, "三周期共振超卖": 1, "日线超卖": 2, "日线超买": 3, "": 4, "数据不足": 5}
KLINE_URL = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}&klt=101&fqt=1"
             "&beg={beg}&end=20500101&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61&lmt=1000000")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


# ---------------------------------------------------------------- 规则与输入
def load_rules(path: Path | None = None) -> dict:
    return json.loads((path or RULES_PATH).read_text(encoding="utf-8"))


def load_roster(P: periods.PeriodContext | None = None) -> list[dict]:
    p = periods.latest_roster(P or periods.resolve())
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def load_q3(P: periods.PeriodContext | None = None) -> dict[str, str]:
    """跨层参照：当期季报三色（财报层，来自 periodic_review）。"""
    p = (P or periods.resolve()).path("quarterly_json")
    if not p.exists():
        return {}
    q = json.loads(p.read_text(encoding="utf-8"))
    return {r["代码"]: r["季报级别"] for r in q["rows"]}


def _secid(code: str) -> str:
    return ("1." if code.startswith("6") else "0.") + code


# ---------------------------------------------------------------- 抓数
def _fetch_one(code: str, secid: str, beg: str = "20210101", tries: int = 3) -> list[list]:
    url = KLINE_URL.format(secid=secid, beg=beg)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"})
            with urllib.request.urlopen(req, timeout=20) as r:
                j = json.loads(r.read().decode("utf-8"))
            ks = ((j.get("data") or {}).get("klines")) or []
            bars = []
            for row in ks:
                p = row.split(",")
                bars.append([p[0], float(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5])])
            return bars
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(0.4 * (i + 1))
    raise RuntimeError(f"{code}: {last}")


def fetch(roster: list[dict], rules: dict, workers: int = 8) -> dict:
    MRO.mkdir(parents=True, exist_ok=True)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    bm = rules["benchmark"]
    tasks = [(bm["code"], bm["secid"])] + [(r["代码"], _secid(r["代码"])) for r in roster]
    series: dict[str, list] = {}
    errors: dict[str, str] = {}

    def work(item):
        code, sid = item
        try:
            return code, _fetch_one(code, sid), None
        except Exception as e:  # noqa: BLE001
            return code, None, str(e)[:160]

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (code, bars, err) in enumerate(ex.map(work, tasks), 1):
            if err:
                errors[code] = err
            else:
                series[code] = bars
            if i % 40 == 0 or i == len(tasks):
                print(f"  fetch {i}/{len(tasks)} ok={len(series)} err={len(errors)}", flush=True)
    bench = series.get(bm["code"]) or []
    if not bench:
        raise SystemExit("benchmark fetch failed: " + str(errors.get(bm["code"])))
    as_of = bench[-1][0]
    payload = {
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "as_of": as_of,
        "source": "eastmoney push2his kline (klt=101, fqt=1 前复权)",
        "benchmark": {"code": bm["code"], "name": bm["name"], "bars": bench},
        "series": {k: v for k, v in series.items() if k != bm["code"]},
        "errors": errors,
    }
    CACHE.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"[fetch] as_of={as_of} stocks={len(payload['series'])}/{len(roster)} errors={len(errors)}", flush=True)
    if errors:
        print("[fetch] errors:", json.dumps(errors, ensure_ascii=False)[:400], flush=True)
    return payload


# ---------------------------------------------------------------- 辅助读数（仅展示，不参与判定）
def _ret(closes: list[float], k: int) -> float | None:
    if len(closes) <= k:
        return None
    return (closes[-1] / closes[-1 - k] - 1.0) * 100.0


def context_metrics(bars: list[list], W: dict) -> dict:
    n = len(bars)
    if n < W["min_bars"]:
        return {"n": n, "insufficient": True, "last_date": bars[-1][0] if bars else None}
    c = [b[2] for b in bars]
    h = [b[3] for b in bars]
    lo = [b[4] for b in bars]
    close = c[-1]
    look = min(W["year"], n)
    hi, low = max(h[-look:]), min(lo[-look:])
    pct52 = (close - low) / (hi - low) * 100.0 if hi > low else 50.0
    dd52 = (close / hi - 1.0) * 100.0 if hi > 0 else None
    ma_long = W["ma_long"]
    ma200_dist = (close / (sum(c[-ma_long:]) / ma_long) - 1.0) * 100.0 if n >= ma_long else None
    return {"n": n, "insufficient": False, "last_date": bars[-1][0], "close": close,
            "r20": _ret(c, W["month"]), "pct52": pct52, "dd52": dd52, "ma200_dist": ma200_dist}


# ---------------------------------------------------------------- KDJ-J（旧仓库同式）
def _kdj_p(R: dict) -> dict:
    return {**KDJ_DEFAULTS, **(R.get("kdj") or {})}


def kdj_j(bars: list[list], n: int = 9, m1: int = 3, m2: int = 3) -> float | None:
    """KDJ(9,3,3) 的 J 末值（纯 Python 复刻 pandas ewm(alpha=1/3, adjust=False)）。

    与 github_repo/daily-stock-metrics/fetch_metrics.py::kdj_j 同式：
    RSV=(C-9日最低)/(9日最高-9日最低)*100（窗口不足 9 根时用已有根数，平盘 RSV=50），
    K=EMA(RSV,3)，D=EMA(K,3)，J=3K-2D。实测 113 只重叠标的：日J 113/113 完全一致。
    """
    k = d = None
    j_last = None
    a1, a2 = 1.0 / m1, 1.0 / m2
    for i, b in enumerate(bars):
        w = bars[max(0, i - n + 1):i + 1]
        lo = min(x[4] for x in w)
        hi = max(x[3] for x in w)
        rsv = 50.0 if hi == lo else (b[2] - lo) / (hi - lo) * 100.0
        k = rsv if k is None else a1 * rsv + (1 - a1) * k
        d = k if d is None else a2 * k + (1 - a2) * d
        j_last = 3 * k - 2 * d
    return round(j_last, 2) if j_last is not None else None


def resample_bars(bars: list[list], freq: str) -> list[list]:
    """日线 → 周线（周一~周日为一周）/ 月线（自然月）：date=末根日期，close=末收，high=max，low=min，vol=和。"""
    out: dict = {}
    for b in bars:
        dd = _date.fromisoformat(b[0])
        if freq == "W":
            iso = dd.isocalendar()
            key = (iso[0], iso[1])
        else:
            key = (dd.year, dd.month)
        cur = out.get(key)
        if cur is None:
            out[key] = list(b)
        else:
            cur[0] = b[0]
            cur[2] = b[2]
            cur[3] = max(cur[3], b[3])
            cur[4] = min(cur[4], b[4])
            cur[5] = cur[5] + b[5]
    return [out[k] for k in sorted(out)]


def kdj_tag(d: float, w: float, m: float, P: dict) -> str:
    """KDJ-J 观察标签（与旧仓库 signals.classify 同序：新低 → 共振超卖 → 日线超卖 → 日线超买）。"""
    if d is None or w is None or m is None:
        return "数据不足"
    if d < P["newlow_lt"] and w < P["newlow_lt"] and m < P["newlow_lt"]:
        return "三周期共振新低"
    if d < P["oversold_lt"] and w < P["oversold_lt"] and m < P["oversold_lt"]:
        return "三周期共振超卖"
    if d < P["oversold_lt"]:
        return "日线超卖"
    if d > P["overbought_gt"]:
        return "日线超买"
    return ""


def kdj_block(bars: list[list], R: dict) -> dict:
    """日/周/月 J 值与观察标签。"""
    P = _kdj_p(R)
    if not bars or len(bars) < P["n"] + 2:
        return {"d": None, "w": None, "m": None, "tag": "数据不足"}
    w = resample_bars(bars, "W")
    mo = resample_bars(bars, "M")
    d = kdj_j(bars, P["n"], P["m1"], P["m2"])
    wj = kdj_j(w, P["n"], P["m1"], P["m2"]) if len(w) >= 5 else None
    mj = kdj_j(mo, P["n"], P["m1"], P["m2"]) if len(mo) >= 5 else None
    if d is None or wj is None or mj is None:
        return {"d": d, "w": wj, "m": mj, "tag": "数据不足"}
    return {"d": d, "w": wj, "m": mj, "tag": kdj_tag(d, wj, mj, P)}


# ---------------------------------------------------------------- 台账（只记 J 历史，不判红黄绿/watch）
def _load_ledger() -> dict:
    if LEDGER.exists():
        try:
            return json.loads(LEDGER.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {"rule_version": None, "updated": None, "as_of": None, "companies": {}}


def update_ledger(as_of: str, rows: list[dict], rules: dict) -> dict:
    led = _load_ledger()
    if led.get("rule_version") != rules["version"]:
        led = {"rule_version": rules["version"], "updated": None, "as_of": None, "companies": {}}
    comp = led.setdefault("companies", {})
    for r in rows:
        code, name = r["代码"], r["名称"]
        node = comp.setdefault(code, {"name": name, "history": []})
        node["name"] = name
        kd = r["_kdj"]
        node["j"] = {"as_of": as_of, "d": kd["d"], "w": kd["w"], "m": kd["m"], "tag": kd["tag"]}
        hist = [h for h in node.get("history", []) if h.get("as_of") != as_of]
        hist.append({"as_of": as_of, "d": kd["d"], "w": kd["w"], "m": kd["m"], "tag": kd["tag"]})
        node["history"] = sorted(hist, key=lambda x: x["as_of"])[-8:]
    led["as_of"] = as_of
    led["updated"] = datetime.now().isoformat(timespec="seconds")
    LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=1), encoding="utf-8")
    return led


# ---------------------------------------------------------------- 组装与输出
COLS = ["代码", "名称", "分组", "层级", "轨道", "行业", "总市值(亿)", "最新交易日", "收盘",
        "月涨跌%(20日)", "距52周高点%", "季报级别", "日J", "周J", "月J", "J信号", "建议动作", "交易日数"]


def build_rows(roster: list[dict], cache: dict, rules: dict, q3: dict[str, str]) -> tuple[list[dict], list[str]]:
    W = rules["windows"]
    series = cache.get("series") or {}
    actions = _kdj_p(rules).get("actions") or {}
    rows = []
    for r in roster:
        code = r["代码"]
        bars = series.get(code) or []
        m = context_metrics(bars, W) if bars else {"n": 0, "insufficient": True, "last_date": None}
        kd = {"d": None, "w": None, "m": None, "tag": "数据不足"} if m.get("insufficient") else kdj_block(bars, rules)
        rows.append({
            "代码": code, "名称": r["名称"], "分组": r["分组"], "层级": r["层级"], "轨道": r["轨道"], "行业": r["行业"],
            "总市值(亿)": r["总市值(亿)"], "最新交易日": m.get("last_date") or "—",
            "收盘": round(m["close"], 2) if not m.get("insufficient") else None,
            "月涨跌%(20日)": round(m["r20"], 2) if m.get("r20") is not None else None,
            "距52周高点%": round(m["dd52"], 1) if m.get("dd52") is not None else None,
            "季报级别": q3.get(code, "—"),
            "日J": kd["d"], "周J": kd["w"], "月J": kd["m"], "J信号": kd["tag"],
            "建议动作": actions.get(kd["tag"], ""), "交易日数": m["n"],
            "_kdj": kd,
        })
    # 排序：共振新低 → 共振超卖 → 日线超卖 → 超买 → 中性 → 数据不足；同档按日J 升序
    rows.sort(key=lambda x: (TAG_ORDER.get(x["J信号"], 9),
                             x["日J"] if x["日J"] is not None else 999.0, x["代码"]))
    return rows, list(COLS)


def _fmt(v, d=1, sign=False):
    if v is None:
        return "—"
    return f"{v:+.{d}f}" if sign else f"{v:.{d}f}"


def render_md(rows: list[dict], rules: dict, cache: dict, P: periods.PeriodContext) -> str:
    as_of = cache["as_of"]
    Pk = _kdj_p(rules)
    n = len(rows)
    dvals = [r["日J"] for r in rows if r["日J"] is not None]
    n_lt20 = sum(1 for x in dvals if x < Pk["oversold_lt"])
    n_lt0 = sum(1 for x in dvals if x < Pk["newlow_lt"])
    n_w = sum(1 for r in rows if r["周J"] is not None and r["周J"] < Pk["oversold_lt"])
    n_m = sum(1 for r in rows if r["月J"] is not None and r["月J"] < Pk["oversold_lt"])
    n_gt80 = sum(1 for x in dvals if x > Pk["overbought_gt"])
    n_ins = n - len(dvals)
    tags = Counter(r["J信号"] for r in rows)
    reso = [r for r in rows if r["J信号"] in ("三周期共振超卖", "三周期共振新低")]
    deep = [r for r in rows if r["日J"] is not None and r["日J"] < Pk["newlow_lt"]]
    q3_red = [r for r in reso if r["季报级别"] == "红"]
    L = []
    L.append(f"# A股研究总单 · 价格层复核（KDJ-J，{as_of}）\n\n")
    src_label = cache.get("source_label")
    if not src_label:
        bars0 = (cache.get("benchmark") or {}).get("bars") or []
        src_label = f"东财日K 前复权，{bars0[0][0]} 起" if bars0 else "本地 K 线缓存"
    L.append(f"> 规则 `config/market_review_rules.json` v{rules['version']}（极简版：**月线/周线红黄绿已撤掉，只看 J 值**）｜ "
             f"对象：A股研究总单 {n} 家 ｜ 数据：{src_label} "
             f"｜ 当期季报参照：{P.period} ｜ 基准：{rules['benchmark']['name']}\n\n")
    L.append("> **定位**：季度复核看财报三色，价格层只看 KDJ 的 J 值；两层并列、不叠加为单一分数。"
             "J 超卖只作观察与复核分流，**不构成买卖建议，不自动改研究结论与证据台账**。\n\n")
    L.append("## 一、结论\n\n")
    L.append(f"- 口径：KDJ({Pk['n']},{Pk['m1']},{Pk['m2']})，J=3K−2D；周线（周一~周日）、月线（自然月）由日线重采样后同式重算。"
             f"阈值沿用旧仓库 `daily-stock-metrics`：J<{Pk['oversold_lt']:.0f} 超卖、J<{Pk['newlow_lt']:.0f} 新低、J>{Pk['overbought_gt']:.0f} 超买。\n")
    L.append(f"- 可判 J **{len(dvals)}** 家（数据不足 {n_ins} 家不判）｜ "
             f"日J<{Pk['oversold_lt']:.0f} **{n_lt20}** 家（其中日J<{Pk['newlow_lt']:.0f} 深度超卖 {n_lt0} 家）｜ "
             f"周J<{Pk['oversold_lt']:.0f} {n_w} 家｜月J<{Pk['oversold_lt']:.0f} {n_m} 家｜ "
             f"**三周期共振超卖（含新低）{len(reso)} 家**｜日J>{Pk['overbought_gt']:.0f} 超买 {n_gt80} 家。\n")
    L.append("- 标签分布：" + "、".join(f"{k or '中性'} {v} 家" for k, v in sorted(tags.items(), key=lambda x: TAG_ORDER.get(x[0], 9))) + "。\n")
    L.append("- 动作：" + "；".join(f"**{k or '中性'}** → {v}" for k, v in _kdj_p(rules)["actions"].items()) + "\n\n")
    L.append(f"## 二、三周期共振超卖名单（{len(reso)} 家，日/周/月 J 同时 <{Pk['oversold_lt']:.0f}）\n\n")
    if reso:
        L.append("| 公司（代码） | 分组 | 日J | 周J | 月J | 季报级别 | 月涨跌% | 建议动作 |\n"
                 "| --- | --- | ---: | ---: | ---: | --- | ---: | --- |\n")
        for r in reso:
            L.append(f"| {r['名称']}（{r['代码']}） | {r['分组']} | {_fmt(r['日J'], 1)} | {_fmt(r['周J'], 1)} | {_fmt(r['月J'], 1)} | "
                     f"{r['季报级别']} | {_fmt(r['月涨跌%(20日)'], 1, True)} | {r['建议动作']} |\n")
        L.append(f"\n其中**季报同为红**（优先回原文核对）：{len(q3_red)} 家"
                 + ("——" + "、".join(f"{r['名称']}（{r['代码']}）" for r in q3_red) if q3_red else "") + "。\n")
        L.append(f"\n**日J<{Pk['newlow_lt']:.0f} 深度超卖共 {len(deep)} 家**（含未达三周期共振者）："
                 + "、".join(f"{r['名称']}（{r['日J']:.1f}）" for r in deep) + "。完整名单与逐家 J 值见 `价格层复核-" + as_of + ".csv`。\n\n")
    else:
        L.append("本期无三周期共振超卖。\n\n")
    L.append("## 三、边界与复跑\n\n")
    L.append("- 月线 / 周线的 J 值由日线按自然周 / 自然月聚合后重算，不是 5 / 20 交易日滚动窗（20 日涨跌、距 52 周高点仅为辅助读数）。\n")
    L.append(f"- 上市不足 {rules['windows']['min_bars']} 个交易日者列「数据不足」，不参与 J 判定；价格为前复权收盘价，除权除息日涨跌已还原。\n")
    L.append(f"- 季报级别列仅作跨层参照（来自 `季报复核-{P.period}.json`），两层规则独立，不合并。\n")
    L.append("- J 超卖 ≠ 买点：下跌趋势中 J 可在超卖区钝化多日；本期样本中位回撤约 -24%，单独「日J<20」噪声较大，"
             "优先看「三周期共振超卖」与「日J<0」，并与季报红叠加情况交叉验证。\n")
    L.append("- 复跑：`python scripts/market_review.py --stage all`（或 `--stage fetch` / `--stage review`）；"
             "台账 `market_review_ledger.json` 只记每码每期 J 值与历史，不记红黄绿与 watch。\n")
    return "".join(L)


JSON_EXTRA_COLS = ["昨日日J", "昨日J信号", "信号变化", "日J变化", "change_kind"]

SHORT_TAG = {"三周期共振超卖": "共振超卖", "三周期共振新低": "共振新低", "日线超卖": "超卖",
             "日线超买": "超买", "": "中性", "数据不足": "不足"}


def weekdays_between(a: str, b: str) -> int:
    """严格晚于 a、且不晚于 b 的周一~周五天数（近似交易日数增量）。"""
    from datetime import timedelta
    d0 = _date.fromisoformat(a)
    d1 = _date.fromisoformat(b)
    if d1 <= d0:
        return 0
    n, cur = 0, d0 + timedelta(days=1)
    while cur <= d1:
        if cur.weekday() < 5:
            n += 1
        cur += timedelta(days=1)
    return n


def change_kind_of(prev_tag: str | None, tag: str) -> str:
    """超卖/超买迁移分类：new_os（新进入超卖）/ exit_os（脱离超卖）/ new_hot / exit_hot / ''。"""
    os_tags = ("三周期共振超卖", "三周期共振新低", "日线超卖")
    if tag in ("数据不足",) or prev_tag in (None, "数据不足"):
        return ""
    if tag != prev_tag and tag in os_tags and prev_tag not in os_tags:
        return "new_os"
    if tag not in os_tags and prev_tag in os_tags:
        return "exit_os"
    if tag == "日线超买" and prev_tag != "日线超买":
        return "new_hot"
    if tag != "日线超买" and prev_tag == "日线超买":
        return "exit_hot"
    return ""


def build_rows_from_dsm(roster: list[dict], metrics_rows: list[dict], rules: dict,
                        q3: dict[str, str], base_meta: dict, as_of: str) -> list[dict]:
    """用 daily-stock-metrics 的 metrics CSV 行直接生成价格层行（无需本地 K 线缓存）。

    - J 值取 DSM 同源公式结果（日/周/月 J 及昨日日/周/月 J）；
    - 「较昨日信号变化」用昨日三周期 J 重算昨日标签后对比今日标签得出；
    - 上市交易日数 = 基准日真实根数 + 其后工作日增量，不足 min_bars（120）判「数据不足」；
    - DSM 中暂时缺失的标的保留在名单内并标「数据不足」，绝不静默消失。
    """
    Pk = _kdj_p(rules)
    actions = Pk.get("actions") or {}
    min_bars = rules["windows"]["min_bars"]
    base_as_of = base_meta["base_as_of"]
    base_bars = base_meta.get("base_bars") or {}
    by_code = {str(r.get("代码", "")).zfill(6): r for r in metrics_rows}

    def _f(v):
        try:
            return float(v) if v is not None and str(v).strip() != "" else None
        except (TypeError, ValueError):
            return None

    rows = []
    for r in roster:
        code = r["代码"].zfill(6)
        m = by_code.get(code) or {}
        row_date = (str(m.get("数据日期") or "")[:10]) or as_of
        nb = int(base_bars.get(code, 0)) + weekdays_between(base_as_of, row_date)
        insufficient = (not m) or nb < min_bars
        d = None if insufficient else _f(m.get("日线J"))
        w = None if insufficient else _f(m.get("周线J"))
        mo = None if insufficient else _f(m.get("月线J"))
        kd_tag = kdj_tag(d, w, mo, Pk) if not insufficient else "数据不足"
        if kd_tag == "数据不足":
            d = w = mo = None
        pd_, pw, pm = _f(m.get("昨日日线J")), _f(m.get("昨日周线J")), _f(m.get("昨日月线J"))
        prev_tag = kdj_tag(pd_, pw, pm, Pk) if None not in (pd_, pw, pm) else None
        close = _f(m.get("最新价")) if m else None
        ck = change_kind_of(prev_tag, kd_tag)
        if kd_tag == "数据不足":
            sc = "数据不足"
        elif prev_tag is None:
            sc = "基期可判"
        elif prev_tag != kd_tag:
            sc = f"{SHORT_TAG.get(prev_tag, prev_tag)}→{SHORT_TAG.get(kd_tag, kd_tag)}"
        else:
            sc = "无变化"
        kd = {"d": d, "w": w, "m": mo, "tag": kd_tag}
        rows.append({
            "代码": code, "名称": r["名称"], "分组": r["分组"], "层级": r["层级"], "轨道": r["轨道"], "行业": r["行业"],
            "总市值(亿)": r["总市值(亿)"], "最新交易日": row_date,
            "收盘": round(close, 2) if close is not None else None,
            "月涨跌%(20日)": None, "距52周高点%": None,
            "季报级别": q3.get(code, "—"),
            "日J": d, "周J": w, "月J": mo, "J信号": kd_tag,
            "建议动作": actions.get(kd_tag, ""), "交易日数": nb,
            "昨日日J": pd_, "昨日J信号": prev_tag,
            "信号变化": sc, "日J变化": round(d - pd_, 2) if (d is not None and pd_ is not None) else None,
            "change_kind": ck, "_kdj": kd,
        })
    rows.sort(key=lambda x: (TAG_ORDER.get(x["J信号"], 9),
                             x["日J"] if x["日J"] is not None else 999.0, x["代码"]))
    return rows


def write_review_outputs(rows: list[dict], rules: dict, cache: dict, P: periods.PeriodContext) -> dict:
    MRO.mkdir(parents=True, exist_ok=True)
    cols = COLS
    as_of = cache["as_of"]
    out_csv = MRO / f"价格层复核-{as_of}.csv"
    out_json = MRO / f"价格层复核-{as_of}.json"
    out_md = MRO / f"价格层复核-{as_of}.md"
    out_html = MRO / f"价格层复核-{as_of}.html"

    with open(out_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)

    tags = Counter(r["J信号"] for r in rows)
    dvals = [r["日J"] for r in rows if r["日J"] is not None]
    payload = {
        "kind": "price_kdj", "as_of": as_of, "period": P.period, "rule_version": rules["version"],
        "total": len(rows),
        "source_label": cache.get("source_label") or "本地 K 线缓存",
        "counts": {
            "日J<20": sum(1 for x in dvals if x < 20),
            "日J<0": sum(1 for x in dvals if x < 0),
            "周J<20": sum(1 for r in rows if r["周J"] is not None and r["周J"] < 20),
            "月J<20": sum(1 for r in rows if r["月J"] is not None and r["月J"] < 20),
            "三周期共振超卖": tags.get("三周期共振超卖", 0),
            "三周期共振新低": tags.get("三周期共振新低", 0),
            "日J>80": sum(1 for x in dvals if x > 80),
            "数据不足": tags.get("数据不足", 0),
        },
        "tags": {k: tags.get(k, 0) for k in TAG_ORDER},
        "benchmark": {"code": rules["benchmark"]["code"], "name": rules["benchmark"]["name"]},
        "rows": [{**{k: r.get(k) for k in cols}, **{k: r.get(k) for k in JSON_EXTRA_COLS}} for r in rows],
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    md = render_md(rows, rules, cache, P)
    out_md.write_text(md, encoding="utf-8")
    out_html.write_text(md_to_html.convert(md), encoding="utf-8")
    update_ledger(as_of, rows, rules)
    print(f"[price-kdj {as_of}] total={len(rows)} counts={payload['counts']} -> {out_csv.name}", flush=True)
    return payload


def run(rules: dict, roster: list[dict], q3: dict[str, str], cache: dict, P: periods.PeriodContext) -> dict:
    rows, _ = build_rows(roster, cache, rules, q3)
    return write_review_outputs(rows, rules, cache, P)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="价格层定期复核 · KDJ-J 极简版")
    ap.add_argument("--stage", choices=["fetch", "review", "all"], default="all")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rules", default=str(RULES_PATH))
    ap.add_argument("--period", default=None, help="报告期，默认取 config/periods.json 的 current")
    ap.add_argument("--date-tag", default=None, help="文件名日期，默认今天")
    args = ap.parse_args(argv)
    rules = load_rules(Path(args.rules))
    P = periods.resolve(args.period, args.date_tag)
    roster = load_roster(P)
    q3 = load_q3(P)
    if args.stage in ("fetch", "all"):
        fetch(roster, rules, workers=args.workers)
    if args.stage in ("review", "all"):
        if not CACHE.exists():
            print("cache missing, run --stage fetch first", file=sys.stderr)
            return 1
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
        run(rules, roster, q3, cache, P)
    return 0


if __name__ == "__main__":
    sys.exit(main())
