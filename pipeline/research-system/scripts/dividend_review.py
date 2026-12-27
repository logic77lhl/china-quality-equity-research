# -*- coding: utf-8 -*-
"""观企 · 高股息 / 股东回报标的介入时机复核引擎（纯标准库，规则版本见 config/dividend_review_rules.json）。

判定顺序（固定，不得跳步）：
  资产类型（金融 / 强周期 / 其他）→ 数据完整性（缺项封顶 C）→ 一票否决（D）→ 质量待解项（B2）
  → 主锚股息率 vs 正常门槛（6%）→ A / B1 / C / D。
口径要点：
  · 主锚 DPS：非强周期 = 2025 年度每股现金分红（中期+年度，实施分配或已通过）；
    强周期 = 近 10 个年度实施分配 DPS 的中位数（正常化，避免周期顶部外推）。
  · 主锚股息率 = 主锚 DPS ÷ 现价（DSM 2026-12-25 快照），只用年度与主锚口径；TTM、东财「近12月股息率」仅作对照列。
  · J 信号（KDJ）不参与判定；结论只输出研究介入条件与条件化观察阈值，不输出买卖建议、目标价或仓位。
用法：
  python scripts/dividend_review.py            # 生成 json / csv / md / html
  python scripts/dividend_review.py --quiet    # 仅打印摘要
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
RS = HERE.parent
WORKSPACE = RS.parent


def _first(*cands: Path) -> Path:
    """按顺序取第一个存在的路径（兼容本地工作区与 GitHub 仓库 pipeline/ 两种目录布局）。"""
    for p in cands:
        if p.exists():
            return p
    return cands[0]


# 卡片：本地 workspace/data/company_cards.json；仓库 repo/data/company_cards.json
CARDS = _first(WORKSPACE / "data" / "company_cards.json", RS.parent.parent / "data" / "company_cards.json")
# DSM 缓存：本地 workspace/card_system/_dsm_cache；仓库 repo/pipeline/card_system/_dsm_cache
CACHE_DIR = _first(WORKSPACE / "card_system" / "_dsm_cache", RS.parent / "card_system" / "_dsm_cache")
FUND = CACHE_DIR / "fundamentals.csv"
DIV = CACHE_DIR / "dividends.csv"
CF = CACHE_DIR / "cashflow.csv"
# 全市场扫描标志：本地 output/full_market_scan/market_dataset.csv；仓库 research-system/data/scan_flags.csv
SCAN = _first(RS / "output" / "full_market_scan" / "market_dataset.csv", RS / "data" / "scan_flags.csv")
Q3 = RS / "output" / "periodic_review" / "季报复核-2026Q3.json"


def _find_val() -> Path:
    pats = ("A股估值基本面预期综合提醒-含季报级别-*.csv", "A股估值基本面预期综合提醒-*.csv")
    for base in (RS / "output", RS.parent.parent / "本期交付"):
        for pat in pats:
            hits = sorted(base.glob(pat)) if base.exists() else []
            if hits:
                return hits[-1]
    return RS / "output" / "A股估值基本面预期综合提醒-含季报级别-2026-12-26.csv"


VAL = _find_val()
RULES = RS / "config" / "dividend_review_rules.json"

CSV_HEADERS = [
    ("code", "代码"), ("name", "名称"), ("industry", "行业"), ("group", "分组"), ("layer", "层级"),
    ("asset_class", "资产类型"), ("grade", "级别"), ("sub", "子级"), ("tier", "档位"),
    ("primary_basis", "主锚口径"), ("dps_primary", "主锚DPS(元)"), ("y_primary", "主锚股息率%"),
    ("y_fy", "FY2025股息率%"), ("dps_fy", "FY2025每股分红(元)"), ("y_ttm", "TTM股息率%"),
    ("price", "现价"), ("price_watch", "观察阈值(现价≤)"), ("to_watch_pct", "距观察价%"),
    ("y_stress", "压力-20%股息率%"), ("y_deep", "深度-30%股息率%"),
    ("ocf_cover_5y", "5年OCF覆盖"), ("ocf_basis", "OCF口径"), ("ocf_5y_yi", "5年累计OCF(亿)"),
    ("div_5y_yi", "5年累计分红(亿)"), ("ocf_cover_fy", "2025单年OCF覆盖"), ("fcf_payout_fy_pct", "2025FCF派息率%"),
    ("payout_fy", "2025分红率%"), ("div_years_5y", "近5年派现年数"), ("consecutive_years", "连续派现年数"),
    ("gap_years_5y", "近5年中断年数"), ("cuts_ge50_5y", "近5年削减≥50%次数"), ("share_chg_5y_pct", "5年股本变动%"),
    ("dps_cv_5y", "DPS5年变异系数"), ("dps_cagr_5y_pct", "DPS5年CAGR%"), ("net_debt_to_equity_pct", "有息负债/归母%"),
    ("g_used_pct", "隐含回报g%"), ("implied_return_pct", "隐含要求回报率%"), ("implied_spread_pp", "隐含回报-r_req(pp)"),
    ("is_cyc", "强周期"), ("is_fin", "金融业"), ("st", "ST"), ("q3", "季报级别"), ("q3_np_yoy", "Q3累计归母同比%"),
    ("q3_rev_yoy", "Q3累计营收同比%"), ("int_debt_ratio", "有息负债率%"), ("int_debt_chg_pp", "有息负债较年初pp"),
    ("pe", "PE-TTM"), ("pe_pct5", "PE5年分位%"), ("val_label", "估值状态"), ("r2", "R2%"), ("r_req", "r_req%"),
    ("spread2", "spread2(pp)"), ("pref_score", "偏好分"), ("pref_rank", "偏好排名"),
    ("veto_text", "否决项"), ("flag_text", "待解项"), ("missing_text", "缺项"), ("wait_text", "等待信号"),
]


def _f(v, d=None):
    if v is None:
        return d
    s = str(v).strip()
    if s in ("", "-", "None", "nan"):
        return d
    try:
        return float(s)
    except (TypeError, ValueError):
        return d


# ---------------------------------------------------------------- 数据载入
def load_rules(path: Path = RULES) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_cards(path: Path = CARDS) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return {c["code"]: c for c in d["cards"]}


def load_fundamentals(path: Path = FUND) -> dict:
    out = defaultdict(dict)
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r.get("quarter") == "4" and _f(r.get("revenue")) is not None and _f(r.get("netProfit")) is not None:
                try:
                    out[r["code"]][int(r["year"])] = r
                except (TypeError, ValueError):
                    continue
    return out


def load_dividends(path: Path = DIV) -> dict:
    out = defaultdict(list)
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            out[r["code"]].append(r)
    return out


def load_cashflow(path: Path = CF) -> dict:
    """现金流量表年报（12-31）经营现金流净额 NETCASH_OPERATE（元）：{code: {year: 元}}。文件缺失时返回空表（回退估算）。"""
    out = defaultdict(dict)
    p = Path(path)
    if not p.exists():
        return out
    with p.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            rd = (r.get("reportDate") or "")[:10]
            if not rd.endswith("-12-31"):
                continue
            v = _f(r.get("NETCASH_OPERATE"))
            if v is None:
                continue
            try:
                out[str(r["code"]).zfill(6)][int(rd[:4])] = v
            except (KeyError, TypeError, ValueError):
                continue
    return out


def load_scan(path: Path = SCAN) -> dict:
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {r["代码"]: r for r in csv.DictReader(fh)}


def load_q3(path: Path = Q3) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return {r["代码"]: r for r in d["rows"]}


def load_val(path: Path = VAL) -> dict:
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return {r["代码"]: r for r in csv.DictReader(fh)}


# ---------------------------------------------------------------- 口径计算
def _year(rep: str):
    try:
        return int((rep or "")[:4])
    except (TypeError, ValueError):
        return None


def dps_year(divs: list, year: int, progress: set) -> float:
    """指定财务年度（reportDate 年）每股现金分红合计，仅计 progress 允许的记录。"""
    s = 0.0
    for d in divs:
        if _year(d.get("reportDate")) == year and d.get("progress") in progress:
            s += _f(d.get("cashPs"), 0.0) or 0.0
    return round(s, 4)


def ttm_dps(divs: list, lo: str, hi: str, impl: str) -> float:
    """近 12 个月已实施（exDate 在 (lo, hi] 内）每股分红合计。"""
    s = 0.0
    for d in divs:
        ex = (d.get("exDate") or "")[:10]
        if d.get("progress") == impl and ex and lo < ex <= hi:
            s += _f(d.get("cashPs"), 0.0) or 0.0
    return round(s, 4)


def impl_series(divs: list, y0: int, y1: int, impl: str) -> dict:
    return {y: dps_year(divs, y, {impl}) for y in range(y0, y1 + 1)}


def normalize_dps(series: dict) -> float | None:
    vals = [v for v in series.values() if v and v > 0]
    return round(statistics.median(vals), 4) if vals else None


def cash_cover_5y(fund_c: dict, cf_c: dict | None, divs: list, impl: str, years: int = 5) -> dict:
    """近 5 年：OCF 优先用现金流量表实际经营现金流净额（NETCASH_OPERATE，年报 12-31）；
    该年度现金流表缺失时回退估算 = 净现比 cfoToNp × 归母净利润，并记 basis（actual/mixed/est）；
    分红总额 = 实施 DPS × 当年总股本。不足 3 个年度或累计分红 ≤ 0 → cover=None（缺项，封顶 C）。"""
    ys = sorted(fund_c.keys())[-years:]
    cf_c = cf_c or {}
    ocf = 0.0
    div_total = 0.0
    used = 0
    n_actual = 0
    n_est = 0
    for y in ys:
        r = fund_c[y]
        npf = _f(r.get("netProfit"))
        sh = _f(r.get("totalShare"))
        if sh is None or sh <= 0:
            continue
        act = cf_c.get(y)
        if act is not None:
            ocf += act
            n_actual += 1
        else:
            c2n = _f(r.get("cfoToNp"))
            if npf is None or c2n is None:
                continue
            ocf += c2n * npf
            n_est += 1
        div_total += dps_year(divs, y, {impl}) * sh
        used += 1
    basis = None
    if used:
        basis = "actual" if n_est == 0 else ("est" if n_actual == 0 else "mixed")
    if used < 3 or div_total <= 0:
        return {"cover": None, "ocf_yi": round(ocf / 1e8, 1) if used else None,
                "div_yi": round(div_total / 1e8, 2) if div_total else None, "years": used,
                "basis": basis, "n_actual": n_actual, "n_est": n_est, "ocf_raw": ocf if used else None}
    return {"cover": round(ocf / div_total, 2), "ocf_yi": round(ocf / 1e8, 1),
            "div_yi": round(div_total / 1e8, 2), "years": used,
            "basis": basis, "n_actual": n_actual, "n_est": n_est, "ocf_raw": ocf}


def div_history(divs: list, impl: str, fy: int) -> dict:
    """连续派现、近 5 年派现年数/中断年数/削减次数。"""
    series = impl_series(divs, 2016, fy, impl)
    paid_years = {y for y, v in series.items() if v and v > 0}
    consec = 0
    for y in range(fy, 1990, -1):
        if y in paid_years:
            consec += 1
        elif y < fy:
            break
    first = min(paid_years) if paid_years else None
    recent = range(fy - 4, fy + 1)
    years_5 = [y for y in recent if y in paid_years]
    gaps = []
    if first is not None:
        for y in recent:
            if y >= first and y not in paid_years and any(k in paid_years for k in range(y + 1, fy + 1)):
                gaps.append(y)
    cuts = 0
    for y in range(fy - 4, fy + 1):
        a, b = series.get(y - 1, 0.0), series.get(y, 0.0)
        if a and b and b / a - 1 <= -0.5:
            cuts += 1
    return {"consecutive_years": consec, "div_years_5y": len(years_5), "gap_years_5y": len(gaps),
            "gap_years": gaps, "cuts_ge50_5y": cuts, "years_5": years_5}


def basis_label(cfg: dict, basis: str | None) -> str:
    labels = ((cfg or {}).get("ocf") or {}).get("basis_labels") or {}
    return labels.get(basis or "", basis or "—")


# ---------------------------------------------------------------- 判定
def evaluate(code: str, card: dict, fund_c: dict, divs: list, scan_r: dict, q3_r: dict,
             val_r: dict | None, cfg: dict, cf_c: dict | None = None) -> dict:
    d = cfg["defaults"]
    dv = cfg["dividend"]
    veto_cfg, flag_cfg, cap_cfg = cfg["vetoes"], cfg["flags"], cfg["caps"]
    fy = int(dv["report_year"])
    progress = set(dv["counted_progress"])
    impl = dv["implemented_progress"]
    lo, hi = dv["ttm_exdate_window"]

    price = _f(card.get("close"))
    st = (scan_r.get("ST") or "").strip() == "True"
    is_fin = (scan_r.get("金融业") or "").strip() == "True"
    is_cyc = (scan_r.get("强周期行业") or "").strip() == "True"
    asset_class = "金融" if is_fin else ("强周期" if is_cyc else "一般")

    dps_fy = dps_year(divs, fy, progress)
    dps_fy_impl = dps_year(divs, fy, {impl})
    dps_ttm = ttm_dps(divs, lo, hi, impl)
    series10 = impl_series(divs, fy - int(dv["normalization"]["years"]) + 1, fy, impl)
    dps_norm = normalize_dps(series10)
    if is_cyc and dps_norm:
        dps_primary, basis = dps_norm, "norm_10y_median"
    else:
        dps_primary, basis = dps_fy, "fy2025"
    y_primary = round(dps_primary / price * 100, 2) if (price and dps_primary) else 0.0
    y_fy = round(dps_fy / price * 100, 2) if (price and dps_fy) else 0.0
    y_ttm = round(dps_ttm / price * 100, 2) if (price and dps_ttm) else 0.0
    y_norm = round(dps_norm / price * 100, 2) if (price and dps_norm) else None
    y_stress = round(y_primary * d["stress_dps_factor"], 2)
    y_deep = round(y_primary * d["deep_dps_factor"], 2)
    price_watch = round(dps_primary / (d["normal_yield_pct"] / 100.0), 2) if dps_primary else None
    to_watch = round((price_watch / price - 1) * 100, 1) if (price and price_watch) else None

    # 现金流覆盖（金融不适用）
    cover = {"cover": None, "ocf_yi": None, "div_yi": None, "years": 0,
             "basis": None, "n_actual": 0, "n_est": 0, "ocf_raw": None}
    if not is_fin and fund_c:
        cover = cash_cover_5y(fund_c, cf_c or {}, divs, impl, 5)
    hist = div_history(divs, impl, fy)

    # 分红率（2025）
    payout_fy = None
    r25 = fund_c.get(fy) if fund_c else None
    if r25 is not None:
        npf, sh = _f(r25.get("netProfit")), _f(r25.get("totalShare"))
        if npf and npf > 0 and sh:
            payout_fy = round(dps_fy * sh / npf * 100, 1)

    # 股本变动（5 年）
    share_chg = None
    if fund_c:
        ys = sorted(fund_c.keys())
        if len(ys) >= 6:
            a, b = _f(fund_c[ys[-6]].get("totalShare")), _f(fund_c[ys[-1]].get("totalShare"))
            if a and b:
                share_chg = round((b / a - 1) * 100, 1)

    # 季报与负债
    q3_level = card.get("q3") or ""
    q3_np_yoy = _f(card.get("q3_np_yoy"))
    q3_rev_yoy = _f(card.get("q3_rev_yoy"))
    int_debt = _f(q3_r.get("有息负债率"))
    int_debt_chg = _f(q3_r.get("较年初(pp)"))
    q3_np_single = _f(q3_r.get("Q3单季归母(亿)"))
    q3_np_cum = _f(q3_r.get("Q3累计归母(亿)"))
    q3_trigger = q3_r.get("触发项") or ""

    vetoes, flags, missing = [], [], []

    def add(lst, code_, text):
        lst.append({"code": code_, "text": text})

    # ---- v1.2.0 红旗（全部落 flags → B2 待解项；不新增否决）
    bal_card = card.get("balance") or {}
    fcf_card = card.get("fcf") or {}
    npf25 = _f(r25.get("netProfit")) if r25 is not None else None
    sh25 = _f(r25.get("totalShare")) if r25 is not None else None
    ocf_fy = (cf_c or {}).get(fy)
    if ocf_fy is None and r25 is not None:
        c2n25 = _f(r25.get("cfoToNp"))
        ocf_fy = c2n25 * npf25 if (c2n25 is not None and npf25 is not None) else None
    div_fy_total = dps_fy * sh25 if (sh25 and dps_fy > 0) else None
    ocf_cover_fy = (round(ocf_fy / div_fy_total, 2)
                    if (not is_fin and ocf_fy is not None and div_fy_total and div_fy_total > 0) else None)
    fcf_fy = _f(fcf_card.get("fcf_fy"))
    fcf_payout_fy_pct = (round(div_fy_total / 1e8 / fcf_fy * 100, 1)
                         if (not is_fin and fcf_fy is not None and fcf_fy > 0 and div_fy_total) else None)
    fcf_yield_fy = _f(fcf_card.get("fcf_yield"))
    int_debt_v, parent_eq_v = _f(bal_card.get("int_debt")), _f(bal_card.get("parent_equity"))
    net_debt_to_equity_pct = (round(int_debt_v / parent_eq_v * 100, 1)
                              if (not is_fin and int_debt_v is not None and parent_eq_v) else None)
    gw_to_eq = _f(bal_card.get("goodwill_to_equity"))
    rec_rev, inv_rev = _f(bal_card.get("receivable_to_rev")), _f(bal_card.get("inventory_to_rev"))
    f_cfg = flag_cfg

    if payout_fy is not None:
        c = f_cfg.get("payout_90_100") or {}
        if c.get("enabled", True) and float(c.get("lower_pct", 90.0)) <= payout_fy <= float(c.get("upper_pct", 100.0)):
            add(flags, "payout_90_100", f"2025 分红率 {payout_fy}%（90–100% 区间，利润缓冲薄）")
    if f_cfg.get("profit_negative", {}).get("enabled", True) and npf25 is not None and npf25 <= 0:
        add(flags, "profit_negative", f"2025 归母净利润 {round(npf25 / 1e8, 2)} 亿 ≤ 0（盈利为负）")
    if not is_fin:
        if (f_cfg.get("fcf_yield_below_div", {}).get("enabled", True) and fcf_yield_fy is not None
                and fcf_yield_fy < (y_fy if y_fy > 0 else 0.0)):
            add(flags, "fcf_yield_below_div",
                f"FCF 收益率 {fcf_yield_fy}% < FY2025 股息率 {y_fy}%（FCF 未覆盖当年分红）")
        if (f_cfg.get("ocf_below_div_latest", {}).get("enabled", True) and ocf_cover_fy is not None
                and ocf_cover_fy < float(f_cfg.get("ocf_below_div_latest", {}).get("max_ratio", 1.0))):
            add(flags, "ocf_below_div_latest",
                f"2025 单年 OCF 覆盖 {ocf_cover_fy} < 1.0（OCF {round((ocf_fy or 0) / 1e8, 1)} 亿 vs 分红 {round((div_fy_total or 0) / 1e8, 1)} 亿）")
        lv_cfg = f_cfg.get("leverage_high") or {}
        if (lv_cfg.get("enabled", True) and net_debt_to_equity_pct is not None
                and net_debt_to_equity_pct > float(lv_cfg.get("int_debt_to_equity_gt_pct", 100.0))):
            add(flags, "leverage_high", f"有息负债/归母净资产 {net_debt_to_equity_pct}% > 100%")
        gw_cfg = f_cfg.get("goodwill_high") or {}
        if (gw_cfg.get("enabled", True) and gw_to_eq is not None
                and gw_to_eq > float(gw_cfg.get("goodwill_to_equity_gt_pct", 30.0))):
            add(flags, "goodwill_high", f"商誉/归母净资产 {gw_to_eq}% > 30%")
        wc_cfg = f_cfg.get("working_capital_high") or {}
        if wc_cfg.get("enabled", True) and rec_rev is not None and inv_rev is not None:
            wc_pct = round(rec_rev + inv_rev, 1)
            if wc_pct > float(wc_cfg.get("rec_plus_inv_to_rev_gt_pct", 60.0)):
                add(flags, "working_capital_high",
                    f"(应收+存货)/营收 {wc_pct}% > 60%（应收 {rec_rev}% + 存货 {inv_rev}%）")

    # ---- v1.2.0 派生：DPS 稳定性和隐含要求回报率（D1/P + g；不是目标价）
    vals5 = [dps_year(divs, y, {impl}) for y in range(fy - 4, fy + 1)]
    mean5 = sum(vals5) / len(vals5) if vals5 else 0.0
    dps_cv_5y = round(statistics.pstdev(vals5) / mean5, 2) if mean5 > 0 else None
    cagr_years = int((cfg.get("derived") or {}).get("dps_cagr_years", 5))
    dps0 = dps_year(divs, fy - cagr_years, {impl})
    dps_cagr_5y_pct = (round(((dps_fy / dps0) ** (1.0 / cagr_years) - 1) * 100, 1)
                       if (dps0 > 0 and dps_fy > 0) else None)
    imp_cfg = cfg.get("implied_return") or {}
    if basis == "norm_10y_median":
        g_used = float(imp_cfg.get("cyclic_growth_pct", 0.0))
    elif dps_cagr_5y_pct is not None:
        g_used = min(max(dps_cagr_5y_pct, float(imp_cfg.get("growth_floor_pct", 0.0))),
                     float(imp_cfg.get("growth_cap_pct", 3.0)))
    else:
        g_used = float(imp_cfg.get("growth_floor_pct", 0.0))
    g_used_pct = round(g_used, 2)
    implied_return_pct = (round(y_primary * (1 + g_used / 100.0) + g_used, 2)
                          if (imp_cfg.get("enabled", True) and price and dps_primary and dps_primary > 0) else None)
    r_req = _f((val_r or {}).get("r_req%"))
    implied_spread_pp = (round(implied_return_pct - r_req, 2)
                         if (implied_return_pct is not None and r_req is not None) else None)

    # ---- 否决项
    if veto_cfg["V0_NO_DIVIDEND"]["enabled"] and dps_fy <= 0:
        add(vetoes, "V0_NO_DIVIDEND", "2025年度无现金分红（含中期+年度，实施或已通过）")
    if veto_cfg["V6_ST"]["enabled"] and st:
        add(vetoes, "V6_ST", "ST")
    v4 = veto_cfg["V4_DOWNTREND"]
    if v4["enabled"] and q3_level == v4["q3_level"] and q3_np_yoy is not None and q3_np_yoy <= v4["q3_np_cum_yoy_le"]:
        add(vetoes, "V4_DOWNTREND", f"季报红且Q3累计归母同比 {q3_np_yoy}% ≤ {v4['q3_np_cum_yoy_le']}%")
    if not is_fin and fund_c:
        if cover["cover"] is None:
            if cap_cfg["ocf_unavailable"]["grade"]:
                add(missing, "ocf_unavailable", "缺5年经营现金流覆盖（不足3个年度或累计分红为0）")
        elif veto_cfg["V1_CASH_COVER"]["enabled"] and (
                cover["cover"] < veto_cfg["V1_CASH_COVER"]["max_ocf_cover_5y"] or (cover["ocf_raw"] or 0) <= 0):
            add(vetoes, "V1_CASH_COVER",
                f"5年OCF覆盖 {cover['cover']} < {veto_cfg['V1_CASH_COVER']['max_ocf_cover_5y']}"
                f"（5年OCF {cover['ocf_yi']}亿 vs 分红 {cover['div_yi']}亿，口径 {basis_label(cfg, cover['basis'])}）")
    if veto_cfg["V3_DIV_INSTABILITY"]["enabled"]:
        g = veto_cfg["V3_DIV_INSTABILITY"]
        if hist["gap_years_5y"] >= g["gap_years_5y_ge"]:
            add(vetoes, "V3_DIV_INSTABILITY", f"近5年派现中断 {hist['gap_years_5y']} 年（{hist['gap_years']}）")
        elif hist["cuts_ge50_5y"] >= g["cuts_ge_50_in_5y_ge"]:
            add(vetoes, "V3_DIV_INSTABILITY", f"近5年DPS削减≥50% 共 {hist['cuts_ge50_5y']} 次")

    # ---- 缺项（封顶 C）
    if is_fin:
        add(missing, "financial_capital_missing", "金融业缺核心一级资本充足率/偿付能力（本仓无字段，须 S1）")
    if hist["div_years_5y"] < cap_cfg["record_short"]["div_years_5y_below"] and dps_fy > 0:
        add(missing, "record_short", f"近5年实际派现仅 {hist['div_years_5y']} 年，记录不足")
    if fund_c and len(fund_c) < cap_cfg["age_short"]["fundamental_years_below"]:
        add(missing, "age_short", f"可用年报仅 {len(fund_c)} 年")

    # ---- 待解项（落在 B2）
    if not is_fin and cover["cover"] is not None and flag_cfg["ocf_cover_weak"]["lower_pct"] / 100 <= cover["cover"] < 1.0:
        add(flags, "ocf_cover_weak", f"5年OCF覆盖 {cover['cover']}（0.6–1.0，分红部分依赖非经营现金）")
    if payout_fy is not None and payout_fy > flag_cfg["payout_over_100"]["threshold_pct"]:
        add(flags, "payout_over_100", f"2025分红率 {payout_fy}% > 100%")
    if q3_level in flag_cfg["q3_yellow"]["levels"]:
        add(flags, "q3_yellow", "季报复核黄（关注项触发）")
    elif q3_level in flag_cfg["q3_red_no_veto"]["levels"]:
        add(missing, "q3_red_no_veto", "季报复核红但未达 V4 阈值（累计归母未 ≤-20%）")
    if hist["consecutive_years"] < flag_cfg["consecutive_lt"]["min_years"]:
        add(flags, "consecutive_lt", f"连续派现 {hist['consecutive_years']} 年 < 5")
    if hist["gap_years_5y"] == flag_cfg["gap_in_5y"]["min_years"] and hist["gap_years_5y"] < veto_cfg["V3_DIV_INSTABILITY"]["gap_years_5y_ge"]:
        add(flags, "gap_in_5y", f"近5年有 1 年派现中断（{hist['gap_years']}）")
    if is_cyc:
        add(flags, "cyclical_normalized", "强周期：主锚用 10 年实施 DPS 中位数（正常化）")

    # ---- 结论
    if vetoes:
        grade, sub = "D", "D"
    elif missing:
        grade, sub = "C", "C"
    elif flags:
        grade, sub = "B", "B2"
    elif y_primary >= d["normal_yield_pct"]:
        grade, sub = "A", "A"
    else:
        grade, sub = "B", "B1"
    tier = ""
    if grade == "B":
        tier = "near" if y_primary >= d["b_near_yield_pct"] else "far"

    # ---- 等待信号
    wait = []
    if grade in ("B", "C"):
        if price_watch and price and price > price_watch:
            wait.append(f"现价 ≤ {price_watch} 元（现价 {price}，需 {to_watch}%）")
        if q3_level in ("黄", "红"):
            wait.append("下一期季报复核转绿/关注项消失")
        if flags and any(f["code"] == "ocf_cover_weak" for f in flags):
            wait.append("5年OCF覆盖回到 ≥ 1.0")
        if flags and any(f["code"] == "payout_over_100" for f in flags):
            wait.append("2025分红率回落至 ≤ 100%")
        if missing and any(m["code"] == "financial_capital_missing" for m in missing):
            wait.append("补齐核心一级资本充足率/偿付能力（S1）且达标")
        if missing and any(m["code"] == "record_short" for m in missing):
            wait.append("连续派现年数达到 3 年以上（补齐历史记录）")
        if flags and any(f["code"] == "consecutive_lt" for f in flags):
            wait.append("连续派现年数达到 5 年")
    if grade == "D":
        wait.append("触发否决项：需 S1 原文核验并确认风险解除后才能重新评估")

    val_info = val_r or {}
    return {
        "code": code, "name": card.get("name"), "industry": card.get("industry"),
        "group": card.get("group"), "layer": card.get("layer"),
        "asset_class": asset_class, "grade": grade, "sub": sub, "tier": tier,
        "primary_basis": basis,
        "dps_primary": dps_primary, "y_primary": y_primary, "y_fy": y_fy, "y_norm": y_norm,
        "dps_fy": dps_fy, "dps_fy_impl": dps_fy_impl, "dps_ttm": dps_ttm, "y_ttm": y_ttm,
        "price": price, "price_watch": price_watch, "to_watch_pct": to_watch,
        "y_stress": y_stress, "y_deep": y_deep,
        "pass_stress_safe": y_stress >= d["stress_safe_yield_pct"],
        "pass_stress_floor": y_deep >= d["stress_floor_yield_pct"],
        "ocf_cover_5y": cover["cover"], "ocf_basis": cover["basis"],
        "ocf_years_actual": cover["n_actual"], "ocf_years_est": cover["n_est"],
        "ocf_5y_yi": cover["ocf_yi"], "div_5y_yi": cover["div_yi"],
        "ocf_cover_fy": ocf_cover_fy, "fcf_payout_fy_pct": fcf_payout_fy_pct,
        "dps_cv_5y": dps_cv_5y, "dps_cagr_5y_pct": dps_cagr_5y_pct,
        "net_debt_to_equity_pct": net_debt_to_equity_pct,
        "g_used_pct": g_used_pct, "implied_return_pct": implied_return_pct,
        "implied_spread_pp": implied_spread_pp,
        "payout_fy": payout_fy, "div_years_5y": hist["div_years_5y"],
        "consecutive_years": hist["consecutive_years"], "gap_years_5y": hist["gap_years_5y"],
        "cuts_ge50_5y": hist["cuts_ge50_5y"], "share_chg_5y_pct": share_chg,
        "is_cyc": is_cyc, "is_fin": is_fin, "st": st,
        "q3": q3_level, "q3_np_yoy": q3_np_yoy, "q3_rev_yoy": q3_rev_yoy,
        "q3_np_single": q3_np_single, "q3_np_cum": q3_np_cum, "q3_trigger": q3_trigger,
        "int_debt_ratio": int_debt, "int_debt_chg_pp": int_debt_chg,
        "debt_to_asset": _f(r25.get("liabilityToAsset")) if r25 is not None else None,
        "pe": _f(card.get("pe")), "pe_pct5": _f(card.get("pe_pct5")),
        "val_label": val_info.get("估值状态") or "", "r2": _f(val_info.get("R2%")),
        "r_req": r_req, "spread2": _f(val_info.get("spread2(pp)")),
        "val_yield": _f(val_info.get("股息率%")), "val_inst": _f(val_info.get("机构数")),
        "pref_score": (card.get("pref") or {}).get("score"), "pref_rank": (card.get("pref") or {}).get("rank"),
        "scan_yield_12m": _f(scan_r.get("近12月股息率")),
        "scan_div_years_5y": _f(scan_r.get("5年派现年数")),
        "jtag": card.get("jtag"),
        "vetoes": vetoes, "flags": flags, "missing": missing, "wait": wait,
    }


def build_rows(cfg: dict | None = None, cards=None, fund=None, div=None, scan=None, q3=None, val=None,
               cf=None) -> list:
    cfg = cfg or load_rules()
    cards = cards if cards is not None else load_cards()
    fund = fund if fund is not None else load_fundamentals()
    div = div if div is not None else load_dividends()
    scan = scan if scan is not None else load_scan()
    q3 = q3 if q3 is not None else load_q3()
    val = val if val is not None else load_val()
    cf = cf if cf is not None else load_cashflow()
    rows = []
    for code in sorted(cards.keys()):
        rows.append(evaluate(code, cards[code], fund.get(code, {}), div.get(code, []),
                             scan.get(code, {}), q3.get(code, {}), val.get(code), cfg,
                             cf.get(code, {})))
    order = {"A": 0, "B": 1, "C": 2, "D": 3}
    rows.sort(key=lambda r: (order[r["grade"]], {"A": 0, "B1": 1, "B2": 2, "C": 3, "D": 4}[r["sub"]],
                             -(r["y_primary"] or 0), -(r["pref_score"] or 0), r["code"]))
    for i, r in enumerate(rows, 1):
        r["seq"] = i
    return rows


# ---------------------------------------------------------------- 输出
def _text(lst) -> str:
    return "；".join(x["text"] for x in lst)


def summarize(rows: list) -> dict:
    from collections import Counter
    c = Counter(r["sub"] for r in rows)
    return {"total": len(rows), "A": c.get("A", 0), "B1": c.get("B1", 0), "B2": c.get("B2", 0),
            "C": c.get("C", 0), "D": c.get("D", 0),
            "ocf_basis": dict(Counter(r["ocf_basis"] for r in rows if r.get("ocf_basis"))),
            "B1_near": sum(1 for r in rows if r["sub"] == "B1" and r["tier"] == "near"),
            "B1_far": sum(1 for r in rows if r["sub"] == "B1" and r["tier"] == "far"),
            "B2_near": sum(1 for r in rows if r["sub"] == "B2" and r["tier"] == "near"),
            "yield_ge_6": sum(1 for r in rows if r["y_primary"] >= 6.0),
            "veto_by": dict(Counter(v["code"] for r in rows for v in r["vetoes"])),
            "flag_by": dict(Counter(f["code"] for r in rows for f in r["flags"])),
            "missing_by": dict(Counter(m["code"] for r in rows for m in r["missing"])),
            "implied_below_req": sum(1 for r in rows if r.get("implied_spread_pp") is not None
                                     and r["implied_spread_pp"] < 0)}


def write_outputs(rows: list, cfg: dict, out_dir: Path | None = None) -> dict:
    o = cfg["outputs"]
    out_dir = Path(out_dir) if out_dir else (RS / o["dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = summarize(rows)
    meta = {
        "title": "观企 · 高股息介入复核", "rule_version": cfg["version"], "snapshot": cfg["snapshot"],
        "defaults": cfg["defaults"], "summary": summary,
        "boundary": cfg["boundary"],
        "note": "S3/派生口径，仅用于研究复核顺序；数据时点见 snapshot；不写证据台账、不改 verified/队列。",
    }
    for r in rows:
        r["veto_text"] = _text(r["vetoes"])
        r["flag_text"] = _text(r["flags"])
        r["missing_text"] = _text(r["missing"])
        r["wait_text"] = "；".join(r["wait"])
    payload = {"meta": meta, "rows": rows}
    jpath = out_dir / o["json"]
    jpath.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    with (out_dir / o["csv"]).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([h for _, h in CSV_HEADERS])
        for r in rows:
            w.writerow(["" if r.get(k) is None else r.get(k) for k, _ in CSV_HEADERS])

    md = render_md(payload)
    (out_dir / o["md"]).write_text(md, encoding="utf-8")

    tpl = (HERE / "dividend_review_template.html").read_text(encoding="utf-8")
    html = tpl.replace("__DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    (out_dir / o["html"]).write_text(html, encoding="utf-8")
    return {"out_dir": str(out_dir), "files": [o["json"], o["csv"], o["md"], o["html"]], "summary": summary}


def render_md(payload: dict) -> str:
    meta, rows = payload["meta"], payload["rows"]
    s = meta["summary"]
    d = meta["defaults"]
    L = []
    A = L.append
    A("# 观企 · 高股息 / 股东回报标的介入时机复核（2026-12-26）\n")
    A(f"> 规则版本 `dividend_review_rules.json` v{meta['rule_version']} ｜ 价格快照 {meta['snapshot']['price_as_of']} ｜ 季报 {meta['snapshot']['q3_review']} ｜ 估值快照 {meta['snapshot']['valuation_as_of']}")
    A("> 边界：研究复核规则，只给研究介入条件（A/B/C/D）与条件化观察阈值，**不是买卖建议、目标价或收益预测**；J 信号不参与判定；数据为 S3/派生口径，不写证据台账（`verified=0`）。\n")
    A("## 1. 一句话结论\n")
    A(f"178 家名单中：**A（研究条件齐备）{s['A']} 家**，B1（资产合格、价格未到）{s['B1']} 家（其中接近门槛 near {s['B1_near']} 家），B2（有待解项）{s['B2']} 家（near {s['B2_near']} 家），C（观察/数据不足）{s['C']} 家，D（否决/不具备条件）{s['D']} 家；主锚股息率 ≥ {d['normal_yield_pct']:.0f}% 共 {s['yield_ge_6']} 家。\n")
    A("## 2. 口径与参数\n")
    A(f"- 主锚 DPS：非强周期 = 2025 年度每股分红（中期+年度，实施或已通过）；强周期 = 近 10 个年度实施分配 DPS 中位数（正常化）。")
    A(f"- 主锚股息率 = 主锚 DPS ÷ 现价；观察阈值 = 主锚 DPS ÷ {d['normal_yield_pct']:.0f}%（现价 ≤ 阈值 表示主锚股息率达到正常门槛）。")
    A(f"- 压力：DPS × {d['stress_dps_factor']} 后股息率 ≥ {d['stress_safe_yield_pct']:.0f}%；深度 DPS × {d['deep_dps_factor']} 后 ≥ {d['stress_floor_yield_pct']:.0f}%。")
    A(f"- A 条件：无否决、无缺项、无待解项、主锚股息率 ≥ {d['normal_yield_pct']:.0f}%；B1 = 无否决/无缺项/无待解项但股息率不足；B2 = 存在待解项（季报黄、现金覆盖 0.6–1.0、分红率 >100%、连续派现 <5 年等）；C = 缺项（金融资本、记录不足、季报红未达 V4）；D = 触发 V0 无分红 / V1 现金覆盖 <0.6 / V3 中断≥2 年或削减≥2 次 / V4 季报红且累计归母 ≤-20% / V6 ST。")
    A(f"- 否决分布：{s['veto_by']}；待解项分布：{s['flag_by']}；缺项分布：{s['missing_by']}；5 年 OCF 口径分布：{s.get('ocf_basis')}（actual=现金流量表实际 NETCASH_OPERATE，mixed/est=缺失年度回退净现比估算）。")
    A("- **v1.2.0 红旗层（只落 B2 待解项，不新增否决）**：`payout_90_100`（2025 分红率 90–100%，利润缓冲薄）、`fcf_yield_below_div`（FCF 收益率 < FY2025 股息率，FCF 未覆盖当年分红）、`ocf_below_div_latest`（2025 单年 OCF 覆盖 <1.0）、`profit_negative`（2025 归母 ≤0）、`leverage_high`（有息负债/归母净资产 >100%）、`goodwill_high`（商誉/归母 >30%）、`working_capital_high`（(应收+存货)/营收 >60%）；非金融适用后四项与现金流项，阈值均写在规则 `flags` 段，行业差异大，只作复核提示。")
    A("- **v1.2.0 派生列**：DPS 5 年变异系数（2021–2025 实施 DPS 总体标准差 ÷ 均值）、DPS 5 年 CAGR（2020→2025，首尾须 >0）、有息负债/归母净资产、2025 单年 OCF 覆盖、2025 FCF 派息率；**隐含要求回报率** r = D1/P + g（D1 = 主锚 DPS × (1+g)，g = min(max(5 年 DPS CAGR, 0), 3%)，强周期取 0），仅与 105 家估值提醒的 `r_req` 对照（`implied_below_req` " + str(s.get('implied_below_req')) + " 家），**不是目标价、不改变任何门槛**。\n")
    for title, sub in (("3. A：研究条件齐备", "A"), ("4. B1-near：资产合格、主锚股息率 ≥5% 但不足 6%", "B1n"),
                       ("5. B1-far：资产合格、股息率 <5%", "B1f")):
        L.append(f"## {title}\n")
        if sub == "A":
            sel = [r for r in rows if r["sub"] == "A"]
        elif sub == "B1n":
            sel = [r for r in rows if r["sub"] == "B1" and r["tier"] == "near"]
        else:
            sel = [r for r in rows if r["sub"] == "B1" and r["tier"] == "far"][:15]
        if not sel:
            A("（无）\n")
        for r in sel:
            A(f"- **{r['name']}（{r['code']}）** 主锚股息率 {r['y_primary']}%（{r['primary_basis']}）｜现价 {r['price']} → 观察阈值 {r['price_watch']}（距 {r['to_watch_pct']}%）｜FY2025 {r['y_fy']}%｜5年OCF覆盖 {r['ocf_cover_5y']}｜2025分红率 {r['payout_fy']}%｜连续派现 {r['consecutive_years']} 年｜季报{r['q3']}")
        A("")
    L.append("## 6. B2：资产基本合格，但有潜在待解项\n")
    sel = [r for r in rows if r["sub"] == "B2" and r["tier"] == "near"][:25]
    for r in sel:
        A(f"- **{r['name']}（{r['code']}）** 主锚股息率 {r['y_primary']}%｜待解：{r['flag_text'] or '—'}｜现价 {r['price']} → 观察阈值 {r['price_watch']}｜季报{r['q3']}")
    A("")
    L.append("## 7. C：观察等待（缺项/记录不足）\n")
    for r in [r for r in rows if r["sub"] == "C"]:
        A(f"- **{r['name']}（{r['code']}）** 主锚股息率 {r['y_primary']}%｜缺项：{r['missing_text'] or '—'}｜等待：{r['wait_text'] or '—'}")
    A("")
    L.append("## 8. D：质量否决或当前不具备条件\n")
    for r in [r for r in rows if r["sub"] == "D"]:
        A(f"- **{r['name']}（{r['code']}）** 主锚股息率 {r['y_primary']}%｜否决：{r['veto_text']}")
    A("")
    A("## 9. 边界与免责声明\n")
    A("- 本表为规则化研究复核产物（S3/派生口径），**不构成买卖建议、目标价或收益预测**；条件化观察阈值只作研究复核触发线。")
    A("- `J 超卖 ≠ 买点`；价格层 KDJ-J 不参与 A/B/C/D 判定。")
    A("- 证据台账 `data/evidence.jsonl` 10 条、`verified=0` 未改动；结论需回 S1 原文核验与独立复核后才可作为研究依据。")
    A("- 规则与参数见 `research-system/config/dividend_review_rules.json` v" + meta["rule_version"] + "；改阈值须升版本号并重跑。")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--out-dir", default="")
    args = ap.parse_args(argv)
    cfg = load_rules()
    rows = build_rows(cfg)
    res = write_outputs(rows, cfg, Path(args.out_dir) if args.out_dir else None)
    if not args.quiet:
        print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
