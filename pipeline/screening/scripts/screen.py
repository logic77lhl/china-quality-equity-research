#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观企全市场初筛 · 计算层（纯标准库，不联网，确定性重算）。

输入（全部在 data/ 下，仓库内快照）：
  a_annual.json.gz       A 股年度业绩关键字段 2000–latest（精简 8 列）
  a_interim.json.gz      A 股 2021–latest 中期分红方案
  a_q3_<year>.json.gz    最新季报归母同比（SJLTZ）
  a_price.json           A 股现价
  a_hist_px.json         A 股历史年末不复权收盘价（code@year）
  hk_annual.json.gz      港股 5 年年度指标（2021–latest）
  live_us.json           美股现行名单（快照，见 fetch.py 说明）
  funnel.json / meta.json / hk_anchor2019.csv
  config/rules.json      口径与权重

输出：
  output/screening.json  三市场名单（含初筛评分）、漏斗、22 年滚动窗口、归因、六条结论

从快照出发的完整链路：本脚本 → build_page.py → 本期交付/全市场初筛-三市场与历史窗口.html
"""
from __future__ import annotations

import argparse
import bisect
import collections
import csv
import gzip
import io
import json
import re
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # pipeline/screening
REPO = ROOT.parent.parent
DATA = ROOT / "data"
CONF = ROOT / "config"
OUT = ROOT / "output"

A_FIN_IND = ("银行", "保险", "证券", "多元金融")
FIN_IND = ("银行", "保险", "证券", "多元金融", "信托")


def jload(p):
    return json.load(io.open(str(p), encoding="utf-8"))


def gzload(p):
    with gzip.open(str(p), "rt", encoding="utf-8") as f:
        return json.load(f)


def jdump(obj, p, indent=1):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    io.open(str(p), "w", encoding="utf-8", newline="\n").write(
        json.dumps(obj, ensure_ascii=False, indent=indent))


# ================================================================ 紧凑快照读取
def load_annual():
    """{year: {code: {code,name,mkt,roe,eps,ocf,desc,ind}}}"""
    raw = gzload(DATA / "a_annual.json.gz")
    out = {}
    for y, rows in raw.items():
        d = {}
        for r in rows:
            d[r[0]] = dict(code=r[0], name=r[1], mkt=r[2], roe=r[3], eps=r[4],
                           ocf=r[5], desc=r[6], ind=r[7])
        out[int(y)] = d
    return out


def load_interim():
    """{year: {code: desc}}"""
    raw = gzload(DATA / "a_interim.json.gz")
    return {int(y): {r[0]: r[1] for r in rows} for y, rows in raw.items()}


def plan(desc):
    """分红说明 → (每股派息(元), 送转比例 r)。兼容「10转X派Y元」「10送X派Y元」「每10股派Y元」。"""
    d = (desc or "").replace(" ", "")
    if not d:
        return None, 0.0
    r = 0.0
    for pat in (r"10送([\d.]+)", r"10转增?([\d.]+)", r"10增([\d.]+)"):
        m = re.search(pat, d)
        if m:
            r += float(m.group(1)) / 10
    if "不分配" in d or "不分红" in d:
        return 0.0, r
    m = re.search(r"每10股派([\d.]+)元", d) or re.search(r"10.*?派([\d.]+)元", d) or re.search(r"派([\d.]+)元", d)
    if m:
        return float(m.group(1)) / 10, r
    m = re.search(r"每股派([\d.]+)元", d)
    if m:
        return float(m.group(1)), r
    if "不派" in d:
        return 0.0, r
    return None, r


def _dividends(rows, y, code, interim):
    """返回 (dps列表(元), 送转比例列表, 含中期合并的每股派息列表)。"""
    pl = [plan(v.get("desc")) for v in rows]
    dps = [p[0] for p in pl]
    rr = [p[1] for p in pl]
    da, out = [], []
    for i, yy in enumerate(range(y - 4, y + 1)):
        mid = plan((interim.get(yy, {}) or {}).get(code))[0] or 0.0
        da.append(None if dps[i] is None else dps[i] / (1 + rr[i]) + mid)
    return dps, rr, da


# ================================================================ A 股现行名单
def live_a(rules, meta):
    year = meta["latest_annual_year"]
    years = list(range(year - 4, year + 1))
    annual, interim = load_annual(), load_interim()
    q3 = gzload(DATA / f"a_q3_{meta['latest_quarter'][:4]}.json.gz")
    px = jload(DATA / "a_price.json")
    boards = set(rules["boards_a"])
    th = rules["thresholds"]

    uni = {}
    for code, x in annual[year].items():
        if x["mkt"] not in boards:
            continue
        nm = x["name"] or ""
        if "ST" in nm or "退" in nm:
            continue
        rows = [annual[y].get(code) for y in years]
        if any(v is None for v in rows):
            continue
        p = px.get(code)
        if not p:
            continue
        eps = [v["eps"] for v in rows]
        roes = [v["roe"] for v in rows]
        ocf = [v["ocf"] for v in rows]
        if any(v is None for v in eps + roes + ocf):
            continue
        dps, rr, da = _dividends(rows, year, code, interim)
        dpay = [da[i] / eps[i] for i in range(5) if da[i] is not None and eps[i] and eps[i] > 0]
        cy = (sum(ocf) / sum(eps)) if sum(eps) > 0 else None
        fin = any(k in (x["ind"] or "") for k in FIN_IND)
        divy = (da[4] / p * 100) if da[4] else 0.0
        uni[code] = dict(
            code=code, name=nm, ind=x["ind"] or "", px=p,
            pe=(p / eps[4]) if eps[4] and eps[4] > 0 else None,
            roes=[round(r, 1) for r in roes], roe_avg=st.mean(roes), roe_min=min(roes),
            cy=cy, div_years=sum(1 for d in dps if d and d > 0),
            payout=(st.mean(dpay) * 100) if dpay else None,
            divy=divy, zx=divy, q3=q3.get(code), np_yoy=None,
            growth=q3.get(code), fin=fin,
        )

    def ok_nf(r):
        return (r["roe_min"] >= th["nonfin"]["roe_min_each_year"] - 0.005
                and r["roe_avg"] >= th["nonfin"]["roe_avg_5y"] - 0.005
                and (r["cy"] or 0) >= th["nonfin"]["cash_to_profit_5y"]
                and r["div_years"] == th["nonfin"]["div_years"]
                and r["payout"] is not None and r["payout"] >= th["nonfin"]["payout_avg_5y"] - 0.05
                and r["pe"] and r["pe"] <= th["nonfin"]["pe_max"]
                and r["divy"] >= th["nonfin"]["div_yield_min"]
                and r["q3"] is not None and r["q3"] >= th["nonfin"]["latest_q_yoy_min"])

    def ok_fin(r):
        return (r["roe_avg"] >= th["fin"]["roe_avg_5y"] - 0.005
                and r["div_years"] == th["fin"]["div_years"]
                and r["payout"] is not None and r["payout"] >= th["fin"]["payout_avg_5y"] - 0.05
                and r["pe"] and r["pe"] <= th["fin"]["pe_max"]
                and r["zx"] >= th["fin"]["div_yield_min"]
                and r["q3"] is not None and r["q3"] >= th["fin"]["latest_q_yoy_min"])

    nf = sorted([r for r in uni.values() if not r["fin"] and ok_nf(r)], key=lambda x: -x["roe_avg"])
    fin = sorted([r for r in uni.values() if r["fin"] and ok_fin(r)], key=lambda x: -x["roe_avg"])
    return dict(n=len(uni), nonfin=nf, fin=fin)


# ================================================================ A 股滚动窗口
def roll_candidates(T, annual, interim, rules):
    """第 T 年窗口（T-4..T 五个年报）过质量 + 分红关的候选（不含估值关、不含价格）。"""
    th = rules["thresholds"]
    boards = set(rules["boards_a"])
    end = annual[T]
    out = {}
    for code, x in end.items():
        if x["mkt"] not in boards:
            continue
        nm = x["name"] or ""
        if "ST" in nm or "退" in nm or code[:1] in "29" or code[:1] == "9":
            continue
        if code.startswith(("200", "900")):
            continue
        rows = [annual[y].get(code) for y in range(T - 4, T + 1)]
        if any(v is None for v in rows):
            continue
        eps = [v["eps"] for v in rows]
        roes = [v["roe"] for v in rows]
        ocf = [v["ocf"] for v in rows]
        if any(v is None for v in eps + roes + ocf):
            continue
        dps, rr, da = _dividends(rows, T, code, interim)
        dp = [da[i] / eps[i] for i in range(5) if da[i] is not None and eps[i] and eps[i] > 0]
        if not dp:
            continue
        avg, mn = st.mean(roes), min(roes)
        cy = (sum(ocf) / sum(eps)) if sum(eps) > 0 else None
        dy = sum(1 for d in dps if d and d > 0)
        po = st.mean(dp) * 100
        fin = any(k in (x["ind"] or "") for k in FIN_IND)
        if fin:
            ok = avg >= th["fin"]["roe_avg_5y"] and dy == 5 and po >= th["fin"]["payout_avg_5y"] - 0.05 and eps[-1] > 0
        else:
            ok = (mn >= th["nonfin"]["roe_min_each_year"] and avg >= th["nonfin"]["roe_avg_5y"]
                  and (cy or 0) >= th["nonfin"]["cash_to_profit_5y"] and dy == 5
                  and po >= th["nonfin"]["payout_avg_5y"] - 0.05)
        if not ok:
            continue
        out[code] = dict(code=code, name=nm, ind=x["ind"] or "", fin=fin,
                         roes=[round(v, 2) for v in roes], roe_avg=round(avg, 2), roe_min=round(mn, 2),
                         eps=eps[-1], cy=None if cy is None else round(cy, 3),
                         payout=round(po, 1), div_years=dy, dps=round(da[-1], 4))
    return out


def build_roll(rules, meta, annual, interim, hist_px):
    """22 个滚动五年窗口 [first_window_end..last_window_end]。"""
    h = rules["history"]
    th = rules["thresholds"]
    out, missing = {}, []
    for T in range(h["first_window_end"], h["last_window_end"] + 1):
        cands = roll_candidates(T, annual, interim, rules)
        nf, fin, miss = [], [], 0
        for c, r in cands.items():
            p = hist_px.get(f"{c}@{T}")
            if not p or p <= 0:
                miss += 1
                missing.append(f"{c}@{T}")
                continue
            pe = p / r["eps"]
            divy = r["dps"] / p * 100
            if pe <= 0:
                continue
            if r["fin"]:
                if pe <= th["fin"]["pe_max"] and divy >= th["fin"]["div_yield_min"]:
                    fin.append(dict(r, px=round(p, 2), pe=round(pe, 2), divy=round(divy, 2)))
            else:
                if pe <= th["nonfin"]["pe_max"] and divy >= th["nonfin"]["div_yield_min"]:
                    nf.append(dict(r, px=round(p, 2), pe=round(pe, 2), divy=round(divy, 2)))
        nf.sort(key=lambda x: -x["roe_avg"])
        fin.sort(key=lambda x: -x["roe_avg"])
        out[str(T)] = dict(window=f"{T - 4}-{T}", cand=len(cands), miss_px=miss, nonfin=nf, fin=fin)
    return out, missing


# ================================================================ 退出归因
REASON_ORDER = ["数据缺失/退市", "盈利下滑 (ROE)", "现金流转弱 (净现比)", "分红中断/减少",
                "分红率下降", "估值变贵 (PE/股息率)"]


def diagnose(code, end_y, annual, interim, px, rules):
    th = rules["thresholds"]
    ys = list(range(end_y - 4, end_y + 1))
    rows = [annual.get(y, {}).get(code) for y in ys]
    if any(v is None for v in rows):
        return "数据缺失/退市", ["数据缺失/退市"]
    eps = [v["eps"] for v in rows]
    roes = [v["roe"] for v in rows]
    ocf = [v["ocf"] for v in rows]
    if any(v is None for v in eps + roes + ocf):
        return "数据缺失/退市", ["数据缺失/退市"]
    fin = any(k in (rows[-1]["ind"] or "") for k in FIN_IND)
    dps, rr, da = _dividends(rows, end_y, code, interim)
    dp = [da[i] / eps[i] for i in range(5) if da[i] is not None and eps[i] and eps[i] > 0]
    avg, mn = st.mean(roes), min(roes)
    cy = (sum(ocf) / sum(eps)) if sum(eps) > 0 else None
    dy = sum(1 for d in dps if d and d > 0)
    po = (st.mean(dp) * 100) if dp else None
    rs = []
    if fin:
        if avg < th["fin"]["roe_avg_5y"]:
            rs.append("盈利下滑 (ROE)")
        if dy != 5:
            rs.append("分红中断/减少")
        if po is None or po < th["fin"]["payout_avg_5y"] - 0.05:
            rs.append("分红率下降")
    else:
        if mn < th["nonfin"]["roe_min_each_year"] or avg < th["nonfin"]["roe_avg_5y"]:
            rs.append("盈利下滑 (ROE)")
        if (cy or 0) < th["nonfin"]["cash_to_profit_5y"]:
            rs.append("现金流转弱 (净现比)")
        if dy != 5:
            rs.append("分红中断/减少")
        if po is None or po < th["nonfin"]["payout_avg_5y"] - 0.05:
            rs.append("分红率下降")
    if eps[-1] is None or eps[-1] <= 0:
        rs.append("盈利下滑 (ROE)")
    if not rs:  # 过了质量四关，只能是估值
        p = px.get(f"{code}@{end_y}")
        if not p or p <= 0:
            rs.append("估值变贵 (PE/股息率)")
        else:
            pe = p / eps[-1]
            divy = (da[-1] / p * 100) if da[-1] else 0.0
            pe_max = th["fin"]["pe_max"] if fin else th["nonfin"]["pe_max"]
            dy_min = th["fin"]["div_yield_min"] if fin else th["nonfin"]["div_yield_min"]
            rs.append("估值变贵 (PE/股息率)" if (pe > pe_max or divy < dy_min) else "其他")
    rs = list(dict.fromkeys(rs))
    main = next((r for r in REASON_ORDER if r in rs), rs[0])
    return main, rs


def attribution(roll, annual, interim, hist_px, rules):
    years = sorted(int(k) for k in roll)
    main_cnt, any_cnt = collections.Counter(), collections.Counter()
    events, by_year = 0, {}
    for t in years[:-1]:
        cur = {x["code"] for x in roll[str(t)]["nonfin"] + roll[str(t)]["fin"]}
        nxt = {x["code"] for x in roll[str(t + 1)]["nonfin"] + roll[str(t + 1)]["fin"]}
        yc = collections.Counter()
        for code in cur - nxt:
            main, rs = diagnose(code, t + 1, annual, interim, hist_px, rules)
            main_cnt[main] += 1
            yc[main] += 1
            for r in rs:
                any_cnt[r] += 1
            events += 1
        by_year[str(t)] = dict(exits=len(cur - nxt), by_main=dict(yc))
    return dict(
        events=events,
        by_main=dict(main_cnt.most_common()),
        by_any=dict(any_cnt.most_common()),
        by_year=by_year,
        note="对每个「T 年在榜、T+1 年出榜」事件，用 T+1 年窗口诊断没过哪一关；主因按 数据缺失 > 盈利 > 现金流 > 分红中断 > 分红率 > 估值变贵 取第一个。",
    )


# ================================================================ 港股现行名单
def live_hk(rules, meta):
    year = meta["latest_annual_year"]
    years = list(range(year - 4, year + 1))
    raw = gzload(DATA / "hk_annual.json.gz")
    H = {}
    for y in years:
        d = {}
        for r in raw[str(y)]:
            if r[2] != f"{y}年年报":
                continue
            d[r[0]] = dict(code=r[0], name=r[1], roe=r[3], hp=r[4], ocf=r[5], dr=r[6],
                           mcap=r[7], dy=r[8], eps=r[9], bps=r[10], org=r[11] or "", np_yoy=r[12])
        H[y] = d
    th, x = rules["thresholds"], rules["thresholds"]["hk_extra"]
    rows = []
    for c, x25 in H[year].items():
        yrs = [H[y].get(c) for y in years]
        if any(v is None for v in yrs):
            continue
        nm = x25["name"]
        if nm.endswith("-R") or "－R" in nm:
            continue
        roes = [v["roe"] for v in yrs]
        hp = [v["hp"] for v in yrs]
        ocf = [v["ocf"] for v in yrs]
        dr = [v["dr"] for v in yrs]
        if any(v is None for v in roes + hp + ocf + dr + [x25["mcap"], x25["dy"], x25["eps"], x25["bps"]]):
            continue
        if any(v <= 0 for v in hp) or x25["eps"] <= 0 or x25["bps"] <= 0:
            continue
        sh = hp[4] / x25["eps"]
        px = x25["mcap"] / sh
        rows.append(dict(code=c, name=nm, org=x25["org"], mcap=x25["mcap"] / 1e8,
                         pe=px / x25["eps"], pb=px / x25["bps"], dy=x25["dy"],
                         roes=[round(v, 1) for v in roes], roe_avg=st.mean(roes), roe_min=min(roes),
                         cy=(sum(ocf) / sum(hp)) if sum(hp) > 0 else None,
                         div_years=sum(1 for v in dr if v and v > 0),
                         payout=st.mean([v for v in dr if v is not None]) * 100 if any(v is not None for v in dr) else None,
                         np_yoy=x25["np_yoy"]))
    rows = [r for r in rows if r["mcap"] >= 50]
    hknf = [r for r in rows if r["org"] == "一般企业"]
    hkfin = [r for r in rows if r["org"] != "一般企业"]

    def ok_nf(r):
        return (all(th["nonfin"]["roe_min_each_year"] <= v <= x["nonfin_roe_max"] for v in r["roes"])
                and r["roe_avg"] >= th["nonfin"]["roe_avg_5y"] and (r["cy"] or 0) >= th["nonfin"]["cash_to_profit_5y"]
                and r["div_years"] == 5 and r["payout"] is not None
                and th["nonfin"]["payout_avg_5y"] - 0.05 <= r["payout"] <= x["nonfin_payout_max"]
                and 0 < r["pe"] <= th["nonfin"]["pe_max"] and r["dy"] >= th["nonfin"]["div_yield_min"]
                and r["np_yoy"] is not None and r["np_yoy"] >= th["nonfin"]["latest_q_yoy_min"])

    def ok_fin(r):
        return (all(v >= 8 for v in r["roes"]) and r["roe_avg"] >= th["fin"]["roe_avg_5y"]
                and r["div_years"] == 5 and r["payout"] is not None and 25 <= r["payout"] <= x["nonfin_payout_max"]
                and 0 < r["pb"] <= x["fin_pb_max"] and 0 < r["pe"] <= x["fin_pe_max"]
                and r["dy"] >= x["fin_div_yield_min"]
                and (r["np_yoy"] is None or r["np_yoy"] >= th["fin"]["latest_q_yoy_min"]))

    nf = sorted([r for r in hknf if ok_nf(r)], key=lambda z: -z["roe_avg"])
    fin = sorted([r for r in hkfin if ok_fin(r)], key=lambda z: -z["roe_avg"])
    return dict(n=len(rows), nonfin=nf, fin=fin)


# ================================================================ 评分
def pct_fn(vals):
    v = sorted(x for x in vals if x is not None)
    n = len(v)

    def f(x):
        if x is None or n == 0:
            return None
        return ((bisect.bisect_left(v, x) + bisect.bisect_right(v, x)) / 2.0) / n * 100.0
    return f


def score_items(items, rules):
    sc = rules["score"]
    w = sc["weights"]
    p_roe = pct_fn([min(i["roe_avg"], sc["roe_cap_for_score"]) if i["roe_avg"] is not None else None for i in items])
    p_min = pct_fn([i["roe_min"] for i in items])
    p_cy = pct_fn([i["cy"] for i in items])
    p_pay = pct_fn([min(i["payout"], sc["payout_cap_for_score"]) if i["payout"] is not None else None for i in items])
    p_dy = pct_fn([i["divy"] for i in items])
    p_pe = pct_fn([i["pe"] for i in items])
    p_g = pct_fn([i["growth"] for i in items])
    mid = sc["neutral"]
    out = []
    for i in items:
        q = sc["q_mix"]["roe_avg"] * p_roe(i["roe_avg"]) + sc["q_mix"]["roe_min"] * p_min(i["roe_min"])
        v = 100.0 - p_pe(i["pe"])
        ret = sc["r_mix"]["payout"] * p_pay(i["payout"]) + sc["r_mix"]["divy"] * p_dy(i["divy"])
        if i["payout"] is not None and i["payout"] > 100:
            ret = min(ret, sc["payout_gt_100_resp_cap"])
        g = p_g(i["growth"]) if i["growth"] is not None else mid
        h = p_cy(i["cy"]) if (i["cy"] is not None and not i["fin"]) else mid
        tot = w["q"] * q + w["v"] * v + w["r"] * ret + w["g"] * g + w["h"] * h
        d = dict(i)
        d.update(sc=round(tot, 1), dims=dict(q=round(q), v=round(v), r=round(ret), g=round(g), h=round(h)))
        out.append(d)
    return sorted(out, key=lambda z: (-z["sc"], z["name"]))


MLP = {"HESM", "WES", "NRP", "ARLP", "WLKP", "EPD", "SGU", "DMLP"}
BJ = {"920950", "920599", "920892", "920663"}


def build_markets(rules, meta):
    A, HK = live_a(rules, meta), live_hk(rules, meta)
    US = [r for r in jload(DATA / "live_us.json") if r["tick"] != "BF_B"]

    a_items, hk_items, us_items = [], [], []
    for r in A["nonfin"] + A["fin"]:
        fin = any(k in (r.get("ind") or "") for k in A_FIN_IND)
        a_items.append(dict(name=r["name"], code=r["code"], ind=r.get("ind", ""), fin=fin,
                            roe_avg=r["roe_avg"], roe_min=r["roe_min"], cy=None if fin else r.get("cy"),
                            payout=r["payout"], divy=r["divy"], pe=r["pe"], growth=r.get("q3"),
                            mcap=None, pb=None))
    for r in HK["nonfin"] + HK["fin"]:
        hk_items.append(dict(name=r["name"], code=r["code"], ind=r.get("org", ""), fin=r["org"] != "一般企业",
                             roe_avg=r["roe_avg"], roe_min=r["roe_min"],
                             cy=None if r["org"] != "一般企业" else r.get("cy"),
                             payout=r["payout"], divy=r["dy"], pe=r["pe"], growth=r.get("np_yoy"),
                             mcap=r["mcap"], pb=r.get("pb")))
    for r in US:
        us_items.append(dict(name=r["name"], code=r["tick"], ind=r.get("ind", ""), fin=r["fin"],
                             roe_avg=r["roe_avg"], roe_min=r["roe_min"], cy=None if r["fin"] else r.get("cy"),
                             payout=r["payout"], divy=r["divy"], pe=r["pe"], growth=r.get("qy"),
                             mcap=r["mcap"], pb=r.get("pb")))

    A_S, HK_S, US_S = score_items(a_items, rules), score_items(hk_items, rules), score_items(us_items, rules)

    a_names = {x["name"].replace("股份", ""): x for x in A_S}
    ah_dup = {}
    for x in HK_S:
        k = x["name"].replace("股份", "")
        if k in a_names:
            ah_dup[x["code"]] = k
            ah_dup[a_names[k]["code"]] = k
    n_dup = len(ah_dup) // 2
    dup_names = sorted(set(ah_dup.values()))

    def tags(market, x):
        t = []
        if x["code"] in ah_dup:
            t.append("A+H")
        if x["fin"]:
            t.append("金融")
        if market == "A" and x["code"] in BJ:
            t.append("北交所")
        if market == "US":
            if x["code"] in MLP:
                t.append("MLP")
            if x["roe_avg"] > 100:
                t.append("ROE>100%")
            if x["mcap"] is not None and x["mcap"] < 10:
                t.append("<10亿$")
        if x["payout"] is not None and x["payout"] > 100:
            t.append("分红率>100%")
        return t

    for mk, rows in (("A", A_S), ("HK", HK_S), ("US", US_S)):
        for x in rows:
            x["tags"] = tags(mk, x)

    total_codes = len(A_S) + len(HK_S) + len(US_S)
    markets = {
        "A": dict(rows=A_S, n=len(A_S), nonfin=sum(1 for x in A_S if not x["fin"]),
                  fin=sum(1 for x in A_S if x["fin"]), sample=A["n"]),
        "HK": dict(rows=HK_S, n=len(HK_S), nonfin=sum(1 for x in HK_S if not x["fin"]),
                   fin=sum(1 for x in HK_S if x["fin"]), sample=HK["n"]),
        "US": dict(rows=US_S, n=len(US_S), nonfin=sum(1 for x in US_S if not x["fin"]),
                   fin=sum(1 for x in US_S if x["fin"]), sample=meta["counts"]["US_live"]["sample"]),
    }
    return markets, dict(codes=total_codes, uniq=total_codes - n_dup, dup=n_dup, dup_names=dup_names)


# ================================================================ 滚动窗口统计
def roll_stats(roll, live_a_codes):
    years_all = sorted(int(k) for k in roll)
    rsets, rmeta, rby = {}, {}, {}
    for t in years_all:
        rows = roll[str(t)]["nonfin"] + roll[str(t)]["fin"]
        rsets[t] = {x["code"] for x in rows}
        for x in rows:
            rmeta.setdefault(x["code"], x)
            rby.setdefault(x["code"], {})[t] = x

    runs = {}
    for c in rmeta:
        ys = [t for t in years_all if c in rsets[t]]
        seg, st0, pv = [], ys[0], ys[0]
        for y in ys[1:]:
            if y == pv + 1:
                pv = y
            else:
                seg.append((st0, pv)); st0 = pv = y
        seg.append((st0, pv))
        runs[c] = seg
    allruns = sorted([(b - a + 1, a, b, c) for c, seg in runs.items() for a, b in seg], reverse=True)

    years, persist = [], []
    for i, t in enumerate(years_all):
        cur = rsets[t]
        prev = rsets[t - 1] if i else set()
        ent, ext = cur - prev, prev - cur
        p5 = None
        if t <= years_all[-1] - 5 and cur:
            p5 = round(len(cur & rsets[t + 5]) / len(cur) * 100)
            persist.append(len(cur & rsets[t + 5]) / len(cur) * 100)
        years.append(dict(t=t, window=f"{t - 4}–{t}", n=len(cur), fin=sum(1 for c in cur if rmeta[c]["fin"]),
                          entries=len(ent), exits=len(ext), keep=len(cur & prev), persist5=p5,
                          new_names=[rby[c][t]["name"] for c in sorted(ent, key=lambda c: -rby[c][t]["roe_avg"])]))

    tenure = [sum(1 for t in years_all if c in rsets[t]) for c in rmeta]
    tdist = collections.Counter()
    for n in tenure:
        k = "1" if n == 1 else "2" if n == 2 else "3–5" if n <= 5 else "6–9" if n <= 9 else "10+"
        tdist[k] += 1

    ever = []
    for c, x in rmeta.items():
        ys = [t for t in years_all if c in rsets[t]]
        ever.append(dict(name=x["name"], code=c, fin=x["fin"], first=ys[0], last=ys[-1],
                         longest=max(b - a + 1 for a, b in runs[c]), total=len(ys), in_live=c in live_a_codes))
    ever.sort(key=lambda r: (r["first"], -r["total"], r["code"]))

    streaks = [dict(n=n, start=a, end=b, code=c, name=rby[c][b]["name"], fin=rby[c][b]["fin"],
                    pe=rby[c][b]["pe"], divy=rby[c][b]["divy"], in_live=c in live_a_codes)
               for n, a, b, c in allruns if n >= 5]

    counts = [len(rsets[t]) for t in years_all if rsets[t]]
    n_ever = len(rmeta)
    n_still = len(set(rmeta) & live_a_codes)
    return dict(
        years=years, streaks=streaks, ever=ever,
        stats=dict(
            n_windows=len(years_all), n_ever=n_ever, n_still=n_still,
            n_live_new=len(live_a_codes - set(rmeta)), n_live=len(live_a_codes),
            max_run=allruns[0][0],
            max_run_names=[rby[c][allruns[0][2]]["name"] for n, a, b, c in allruns if n == allruns[0][0]],
            avg_persist=round(sum(persist) / len(persist)) if persist else None,
            avg_list=round(sum(counts) / len(counts), 1) if counts else None,
            max_list=max(counts) if counts else None, min_list=min(counts) if counts else None,
            empty_years=[t for t in years_all if not rsets[t]],
            n_streak7=sum(1 for s in streaks if s["n"] >= 7),
            streak7_fin=sum(1 for s in streaks if s["n"] >= 7 and s["fin"]),
            streak7_nonfin=[(s["name"], s["n"], s["start"], s["end"]) for s in streaks
                            if s["n"] >= 7 and not s["fin"]],
            tenure_dist=dict(tdist),
            ever_2y=sum(1 for n in tenure if n <= 2),
        ),
    )


# ================================================================ 结论
def conclusions(markets, totals, hist, att, meta):
    s = hist["stats"]
    A, HK, US = markets["A"], markets["HK"], markets["US"]
    reasons = att.get("by_main", {}) if att else {}
    ev = att.get("events", 0) if att else 0
    top_reason = sorted(reasons.items(), key=lambda kv: -kv[1])[:3] if reasons else []
    sample = A["sample"] + HK["sample"] + US["sample"]
    ns = [y["n"] for y in hist["years"]]
    last3 = [y["n"] for y in hist["years"][-3:]]
    nonfin10 = [x for x in hist["streaks"] if x["n"] >= 10 and not x["fin"]]
    nonfin10_txt = "、".join(f"{x['name']}（{x['start']}–{x['end']}，{x['n']} 年）" for x in nonfin10) or "无"

    def pct(n):
        return round(n / ev * 100) if ev else None

    out = []
    out.append(dict(
        k="门槛极严，稀缺的是「同时便宜」",
        v=f"{totals['uniq']} 家",
        text=f"三个市场 {sample:,} 家样本里，用同一套质量 + 估值 + 分红门槛，现在只有 {totals['uniq']} 家"
             f"（A 股 {A['n']}、港股 {HK['n']}、美股 {US['n']}，去重后）过关。"
             f"A 股 {A['sample']:,} 家里 {A['n']} 家（{A['n'] / A['sample'] * 100:.1f}%）；光第一关「ROE 每年 ≥12%」就砍掉 93%。"))
    out.append(dict(
        k="通过不是永久标签：5 年留存约三分之一",
        v=f"{s['avg_persist']}%",
        text=f"22 年滚动窗口里一共 {s['n_ever']} 家上过榜，每年在榜中位数 {st.median(ns):.0f} 家；"
             f"入榜 5 年后还在榜的只有 {s['avg_persist']}%。{s['ever_2y']}/{s['n_ever']} 家（{s['ever_2y'] / s['n_ever'] * 100:.0f}%）"
             f"只在一两年里出现过，在榜满 10 年的只有 {s['tenure_dist'].get('10+', 0)} 家。"))
    if ev:
        det = "、".join(f"{k} {pct(v)}%" for k, v in top_reason)
        out.append(dict(
            k="出榜一半是赚少了，三分之一是贵了",
            v=f"{pct(top_reason[0][1])}%",
            text=f"{ev} 次「上年在榜、下年出榜」的退出事件里，主因：{det}。"
                 f"ROE 掉下「每年 12% / 五年均值 15%」的硬线是最常见原因；其次是变贵（PE 越过 20 倍或股息率跌破 2%）；"
                 f"真正因为分红中断或分红率下降的最少。"))
    out.append(dict(
        k="能在榜上待久的，几乎只有一种公司",
        v=f"{s['max_run']} 年",
        text=f"连续在榜最久 {s['max_run']} 年：{'、'.join(s['max_run_names'])}；连续 ≥7 年共 {s['n_streak7']} 段，金融占 {s['streak7_fin']} 段。"
             f"连续 ≥10 年的非金融只有 {nonfin10_txt}。"
             f"低增长 + 高分红 + 低估值，才是「长期便宜」的常态。"))
    out.append(dict(
        k="榜单是周期出现的，不是稳定存在的",
        v=(f"{'、'.join(str(y) for y in s['empty_years'])} 空榜" if s["empty_years"] else f"{min(ns)}–{max(ns)} 家"),
        text=(f"2007 年整榜为空（16 家过了质量关，最低 PE 22.1）；2008 年立刻新进 "
              f"{next(y['entries'] for y in hist['years'] if y['t'] == 2008)} 家。"
              f"近三年在榜 {min(last3)}–{max(last3)} 家，不是门槛松了，是便宜的高分红公司变多了。"
              if s["empty_years"] else f"近三年在榜 {min(last3)}–{max(last3)} 家。")))
    out.append(dict(
        k="今天的名单，八成来自同一批老面孔",
        v=f"{round(s['n_still'] / s['n_live'] * 100)}%",
        text=f"现行 A 股 {s['n_live']} 家里 {s['n_still']} 家（{round(s['n_still'] / s['n_live'] * 100)}%）曾在 22 年滚动榜上出现过；"
             f"只是今年才第一次上榜的有 {s['n_live_new']} 家。"))
    return out


# ================================================================ main
def compute():
    rules, meta = jload(CONF / "rules.json"), jload(DATA / "meta.json")
    funnel = jload(DATA / "funnel.json")
    annual, interim = load_annual(), load_interim()
    hist_px = jload(DATA / "a_hist_px.json")

    roll, missing = build_roll(rules, meta, annual, interim, hist_px)
    jdump(roll, DATA / "history_roll.json")
    markets, totals = build_markets(rules, meta)
    live_a_codes = {x["code"] for x in markets["A"]["rows"]}
    hist = roll_stats(roll, live_a_codes)
    att = attribution(roll, annual, interim, hist_px, rules)
    jdump(att, DATA / "attribution.json")

    roll16 = len(set().union(*[{x["code"] for x in roll[str(t)]["nonfin"] + roll[str(t)]["fin"]}
                               for t in range(2004, 2020)]))
    hist["stats"]["roll16"] = roll16
    hist["stats"]["old_hist"] = meta["counts"].get("old_cut_hist", 51)
    hist["stats"]["cut_pct"] = round((roll16 - hist["stats"]["old_hist"]) / roll16 * 100)

    anchor_rows = list(csv.DictReader(io.open(str(DATA / "hk_anchor2019.csv"), encoding="utf-8-sig")))
    anchor_set = {r["股票代码"].split(".")[0].strip().zfill(5) + ".HK" for r in anchor_rows}
    hk_anchor = dict(n=len(anchor_rows),
                     overlap=sorted(x["name"] for x in markets["HK"]["rows"] if x["code"] in anchor_set))

    out = dict(meta=meta, rules_version=rules["version"], markets=markets, totals=totals,
               funnel=funnel, history=hist, attribution=att, hk_anchor=hk_anchor,
               missing_px=missing)
    out["conclusions"] = conclusions(markets, totals, hist, att, meta)
    jdump(out, OUT / "screening.json")
    return out


def main():
    out = compute()
    mk = out["markets"]
    print(json.dumps(dict(A=mk["A"]["n"], HK=mk["HK"]["n"], US=mk["US"]["n"], uniq=out["totals"]["uniq"],
                          ever=out["history"]["stats"]["n_ever"],
                          persist=out["history"]["stats"]["avg_persist"],
                          exits=out["attribution"]["events"],
                          missing_px=len(out.get("missing_px") or []),
                          main=out["attribution"]["by_main"]), ensure_ascii=False))


if __name__ == "__main__":
    main()
