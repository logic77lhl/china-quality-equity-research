# -*- coding: utf-8 -*-
"""从 DSM 基本面/分红/行情缓存 + 观企总单/季报/队列/德业档案，生成 178 家公司目录与卡片页。

纯 Python 标准库；无外部 pip 依赖；不写证据台账、不改 verified、不输出买卖建议或目标价。
用法：
  python build_cards.py            # 在线从 DSM 取最新 CSV（带本地缓存）
  python build_cards.py --offline  # 只用 card_system/_dsm_cache 中的缓存
"""
from __future__ import annotations

import argparse
import bisect
import csv
import io
import json
import os
import re
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

from period import check_stale, load as load_period

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent
PERIOD = load_period()
REPO = WORKSPACE.parent
RS = WORKSPACE / "research-system"
CACHE = Path(os.environ.get("DSM_CARD_CACHE", str(HERE / "_dsm_cache")))
MIX_PATH = REPO / "data" / "business_mix.json"
DSM_REPO = "logic77lhl/daily-stock-metrics"

UA = "guanqi-company-cards/1.0"


def _http(url: str, timeout: int = 30, attempts: int = 2, accept: str = "application/vnd.github+json") -> bytes:
    headers = {"User-Agent": UA, "Accept": accept, "Cache-Control": "no-cache"}
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {tok}"
    last = None
    for i in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
                return r.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i < attempts - 1:
                time.sleep(1.2)
    raise RuntimeError(f"GET {url} failed: {last}")


def dsm_csv(relpath: str, offline: bool = False) -> tuple[str, str]:
    """返回 (csv_text, source_tag)。优先本地缓存（离线模式必用缓存）。"""
    CACHE.mkdir(parents=True, exist_ok=True)
    fp = CACHE / Path(relpath).name
    if fp.exists():
        return fp.read_text(encoding="utf-8-sig"), "cache"
    if offline:
        raise FileNotFoundError(f"离线缓存缺失：{fp}")
    raw = None
    # 优先走 Contents API：raw.githubusercontent.com 的 CDN 可能缓存旧版（实测 dividends.csv
    # 推送后 raw 仍回退旧内容，导致本地分红表比线上少 23 行）。
    try:
        raw = _http(f"https://api.github.com/repos/{DSM_REPO}/contents/{relpath}?ref=main",
                    timeout=40, attempts=2, accept="application/vnd.github.raw+json")
    except Exception:  # noqa: BLE001
        raw = _http(f"https://raw.githubusercontent.com/{DSM_REPO}/main/{relpath}", timeout=25, attempts=2)
    txt = raw.decode("utf-8-sig")
    fp.write_text(txt, encoding="utf-8", newline="\n")
    return txt, "dsm"


def _f(v, default=None):
    try:
        if v is None or str(v).strip() == "":
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _round(v, n=1):
    return None if v is None else round(v, n)


def _pct(v, n=1):
    return None if v is None else round(v * 100, n)


def load_roster() -> list[dict]:
    with (RS / "output/A股研究总单-2026版-2026-12-26.csv").open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def load_q3() -> dict:
    # 季报文件名来自 research-system/config/periods.json（经 period.py 适配），换季只改配置
    return {r["代码"]: r for r in json.loads(
        (RS / "output/periodic_review" / PERIOD["review_json"]).read_text(encoding="utf-8"))["rows"]}


def load_cards() -> dict:
    q = json.loads((RS / "output/research_queue.json").read_text(encoding="utf-8"))
    p = json.loads((RS / "output/p1_additions.json").read_text(encoding="utf-8"))
    out = {}
    for c in q.get("cards", []) + p.get("cards", []):
        out[c["code"]] = c
    return out


def load_facts() -> dict:
    """远端仓库使用精简 facts（避免提交 1.5MB 全量队列）；本地可回退全量队列文件。"""
    fp = RS / "output/company_card_facts.json"
    if fp.exists():
        return json.loads(fp.read_text(encoding="utf-8"))
    return {"cards": load_cards(), "deye_dossier": deye_dossier()}


def load_price(as_of: str) -> dict:
    """价格层复核 JSON（含 J 信号与较昨日变化），缺省回退 DSM metrics CSV。"""
    p = RS / "output/market_review" / f"价格层复核-{as_of}.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        return {r["代码"]: r for r in d.get("rows", [])}, d
    return {}, {}


def parse_core_indicator(s: str) -> dict:
    """从总单「核心指标」文本解析 5 年 ROE / ROIC / 净现比 / 毛利率。

    兼容两种写法：`5年加权ROE: 最低29.3%/平均37.1%` 与 `5年ROE最低13.1%/均值28.0%`。
    """
    out = {}
    m = re.search(r"5年(?:加权)?ROE\s*[:：]?\s*最低\s*([\d.\-]+)%\s*/\s*(?:均值|平均)\s*([\d.\-]+)%", s or "")
    if m:
        out["roe_min5"], out["roe_avg5"] = float(m.group(1)), float(m.group(2))
    if "roe_avg5" not in out:
        # 变体：`5年ROE均值32.5%（区间21.9%–45.3%）`
        m = re.search(r"5年ROE均值\s*([\d.\-]+)%\s*[（(]\s*区间\s*([\d.\-]+)%\s*[–—\-~至]+\s*([\d.\-]+)%", s or "")
        if m:
            out["roe_avg5"], out["roe_min5"] = float(m.group(1)), float(m.group(2))
    if "roe_avg5" not in out:
        # 变体：`5年均ROE 17.6%`（仅有均值）
        m = re.search(r"5年均ROE\s*([\d.\-]+)%", s or "")
        if m:
            out["roe_avg5"] = float(m.group(1))
    m = re.search(r"5年均ROIC\s*([\d.\-]+)%", s or "")
    if m:
        out["roic_avg5"] = float(m.group(1))
    m = re.search(r"5年累计净现比\s*([\d.\-]+)", s or "")
    if m:
        out["netcash5"] = float(m.group(1))
    m = re.search(r"2025毛利率\s*([\d.\-]+)%", s or "")
    if m:
        out["gm2025"] = float(m.group(1))
    return out


def parse_key_facts(facts: list[str]) -> dict:
    out = {}
    for f in facts or []:
        m = re.search(r"2025 分红率\s*([\d.]+)%", f)
        if m:
            out["payout2025"] = float(m.group(1))
        m = re.search(r"PE-TTM\s*([\d.]+)x，5 年分位\s*([\d.]+)%", f)
        if m:
            out["pe_ttm"], out["pe_pct5"] = float(m.group(1)), float(m.group(2))
        m = re.search(r"估值：(深度偏低|偏低|合理|偏高|深度偏高)", f)
        if m:
            out["valuation"] = m.group(1)
        m = re.search(r"5 年 ROE 最低\s*([\d.]+)%\s*/\s*均值\s*([\d.]+)%", f)
        if m:
            out["roe_min5"], out["roe_avg5"] = float(m.group(1)), float(m.group(2))
        m = re.search(r"5 年均 ROIC\s*([\d.]+)%", f)
        if m:
            out["roic_avg5"] = float(m.group(1))
        m = re.search(r"5 年累计净现比\s*([\d.]+)", f)
        if m:
            out["netcash5"] = float(m.group(1))
        m = re.search(r"2025 毛利率\s*([\d.]+)%", f)
        if m:
            out["gm2025"] = float(m.group(1))
    return out


def deye_dossier() -> dict:
    """提取德业完整研究档案的一页结论与护城河判断（原文摘要，非新结论）。"""
    p = RS / "research/605117-德业股份/德业股份-第一份完整企业研究档案-2026-12-24.md"
    if not p.exists():
        return {}
    txt = p.read_text(encoding="utf-8")
    sec = txt.split("### 0.1 三句话", 1)
    three = []
    if len(sec) > 1:
        block = sec[1].split("### 0.2", 1)[0]
        three = [re.sub(r"\s+", " ", x).strip() for x in re.findall(r"^\d+\.\s+(.+)$", block, re.M)][:3]
    moat = ""
    m = re.search(r"\|\s*J2\s*\|\s*(.+?)\s*\|\s*推断\s*\|", txt)
    if m:
        moat = m.group(1).strip()
    return {
        "title": "第一份完整企业研究档案（草稿 · 待独立复核）",
        "three_lines": three,
        "moat_judgement": moat,
        "boundary": "研究草稿，verified=0；不支持买入/卖出/目标价。",
    }


# ---- 观企偏好分（用户 2026-12-26 确认口径：质量 40 / 估值 25 / 股东回报 15 / 成长 10 / 季报健康 10）----
# 仅用于研究复核顺序；J 信号属价格层，独立展示、不计入；不构成买卖建议、目标价或收益预测。
PREF_WEIGHTS = {"quality": 0.40, "val": 0.25, "ret": 0.15, "growth": 0.10, "health": 0.10}
PREF_DIMS = [("quality", "质量"), ("val", "估值"), ("ret", "股东回报"), ("growth", "成长"), ("health", "季报健康")]
PREF_NEUTRAL = 50.0
PREF_LABELS = {
    "roe_avg5": "ROE 5年均值", "roe_min5": "ROE 5年最低", "roic_avg5": "ROIC 5年均值",
    "netcash5": "5年累计净现比", "pe_inv": "PE-TTM", "pe_pct5": "PE 5年分位",
    "payout2025": "2025分红率", "div_yield": "股息率", "q3_rev_yoy": "Q3营收同比",
    "q3_np_yoy": "Q3归母同比", "q3": PERIOD["review_col"],
}
Q3_HEALTH = {"绿": 100.0, "黄": 55.0, "红": 10.0}


def _pctl(pairs, higher_better: bool = True) -> dict:
    """名单内百分位（0–100，平均秩处理并列）；原始值缺失返回 None。"""
    vals = sorted(v for _, v in pairs if v is not None)
    n = len(vals)
    out = {}
    for k, v in pairs:
        if v is None or n == 0:
            out[k] = None
            continue
        lo = bisect.bisect_left(vals, v)
        hi = bisect.bisect_right(vals, v)
        p = (lo + 0.5 * (hi - lo)) / n * 100.0
        out[k] = p if higher_better else 100.0 - p
    return out


def attach_draft_summary(cards: list[dict]) -> None:
    """把公开仓内 data/draft_summary.json（仅计数）挂到卡片 research_status 与 draft，供公开 CI 直接读取。"""
    dp = REPO / "data" / "draft_summary.json"
    ds = {}
    if dp.exists():
        try:
            ds = (json.loads(dp.read_text(encoding="utf-8")) or {}).get("companies", {}) or {}
        except Exception:
            ds = {}
    for c in cards:
        d = ds.get(c["code"])
        if d:
            c["draft"] = d
            c["research_status"] = "草稿台账待人工签认"


def compute_pref(cards: list[dict]) -> dict:
    """返回 {code: {"score", "rank", "parts", "miss", "na"}}。

    规则（总权重 quality40/val25/ret15/growth10/health10、缺项 50 中性与 J 不进分不变）：
    - 分红率 >100%（透支分红红旗，与高股息 payout_over_100 对齐）：分红率有效值按 100% 封顶算百分位，
      且股东回报子分 ret 上限压回 50 中性，不再奖励透支分红；原因写入 na 说明。
    - 金融业 ROIC/净现比不适用的缺项仍按 50 中性处理（实测金融 ROE 在 178 家百分位多低于 50，50 中性并未压分），
      在 miss 中原样标注，不擅自改成推高/压低总分的归一算法。
    """
    getters = {
        "roe_avg5": (lambda c: c["core"].get("roe_avg5"), True),
        "roe_min5": (lambda c: c["core"].get("roe_min5"), True),
        "roic_avg5": (lambda c: c["core"].get("roic_avg5"), True),
        "netcash5": (lambda c: c["core"].get("netcash5"), True),
        "pe_inv": (lambda c: (1.0 / c["pe"]) if (c.get("pe") and c["pe"] > 0) else None, True),
        "pe_pct5": (lambda c: c.get("pe_pct5"), False),
        "payout2025": (lambda c: (min(c.get("payout2025"), 100.0) if c.get("payout2025") is not None else None), True),
        "div_yield": (lambda c: c.get("div_yield"), True),
        "q3_rev_yoy": (lambda c: c.get("q3_rev_yoy"), True),
        "q3_np_yoy": (lambda c: c.get("q3_np_yoy"), True),
    }
    P = {key: _pctl([(c["code"], fn(c)) for c in cards], hb) for key, (fn, hb) in getters.items()}
    tmp = []
    for c in cards:
        k = c["code"]
        miss, na = [], []

        def subw(pairs):
            total = 0.0
            for key, w in pairs:
                v = P[key].get(k)
                if v is None:
                    v = PREF_NEUTRAL
                    miss.append(PREF_LABELS[key])
                total += w * v
            return total

        ret_raw = subw((("payout2025", .5), ("div_yield", .5)))
        payout = c.get("payout2025")
        if payout is not None and payout > 100.0:
            ret_val = min(ret_raw, PREF_NEUTRAL)
            na.append("分红率>100%红旗：回报分封顶50")
        else:
            ret_val = ret_raw

        parts = {
            "quality": round(subw((("roe_avg5", .25), ("roe_min5", .25), ("roic_avg5", .25), ("netcash5", .25))), 1),
            "val": round(subw((("pe_inv", .55), ("pe_pct5", .45))), 1),
            "ret": round(ret_val, 1),
            "growth": round(subw((("q3_rev_yoy", .5), ("q3_np_yoy", .5))), 1),
            "health": 0.0,
        }
        h = Q3_HEALTH.get(c.get("q3") or "")
        if h is None:
            h = PREF_NEUTRAL
            miss.append(PREF_LABELS["q3"])
        parts["health"] = round(h, 1)
        score = round(sum(parts[d] * w for d, w in PREF_WEIGHTS.items()), 1)
        tmp.append((c["seq"], k, score, parts, miss, na))
    order = sorted(tmp, key=lambda x: (-x[2], x[0]))
    out = {}
    for _, code, score, parts, miss, na in order:
        rank = 1 + sum(1 for x in tmp if x[2] > score)
        out[code] = {"score": score, "rank": rank, "parts": parts, "miss": miss, "na": na}
    return out


def dividend_link_html() -> str:
    """延伸页面入口：高股息介入观察（文件名取自规则配置 outputs.html）。"""
    try:
        r = json.loads((RS / "config" / "dividend_review_rules.json").read_text(encoding="utf-8"))
        name = r["outputs"]["html"].replace("{date}", r["snapshot"]["scan_as_of"])
        ver = r.get("version", "")
        return f'<a href="本期交付/{name}">高股息介入观察 · A/B/C/D 研究介入等级（规则 v{ver}）</a>'
    except Exception:  # noqa: BLE001
        return '<span>高股息介入观察（待生成）</span>'


FIN_TEMPLATES = {"B", "I", "S"}


def _dsm_csv_opt(relpath: str, offline: bool = False) -> str:
    """可选 DSM 缓存：文件缺失/拉取失败时返回空串，不阻塞卡片生成。"""
    try:
        txt, _ = dsm_csv(relpath, offline)
        return txt
    except Exception:  # noqa: BLE001
        return ""


def _annual_map(txt: str) -> dict:
    """{code: {year: row}}：只取 reportDate 为 12-31 的年报行（现金流/资产负债表同口径）。"""
    out = defaultdict(dict)
    if not txt:
        return out
    for r in csv.DictReader(io.StringIO(txt)):
        rd = (r.get("reportDate") or "")[:10]
        if len(rd) == 10 and rd[4] == "-" and rd[5:7] == "12":
            try:
                out[str(r["code"]).zfill(6)][int(rd[:4])] = r
            except (KeyError, ValueError):
                continue
    return out


def _yi(v):
    """元 → 亿元（保留 2 位）；None 透传。"""
    return None if v is None else round(v / 1e8, 2)


def attach_fcf_balance(cards: list, cf_txt: str, bal_txt: str) -> dict:
    """给每张卡挂 fcf / balance 派生指标（年报口径）并返回 fcf_meta。

    FCF = NETCASH_OPERATE − CONSTRUCT_LONG_ASSET（现金流量表，年报累计）；
    净现金 = MONETARYFUNDS − (SHORT_LOAN+LONG_LOAN+BOND_PAYABLE+NONCURRENT_LIAB_1YEAR)；
    金融（模板 B/I/S：银行/保险/券商）：FCF、净现金、流动比率一律 None（不适用，不以 0 替代）。
    """
    cf_ann = _annual_map(cf_txt)
    bal_ann = _annual_map(bal_txt)
    cf_latest = ""
    for r in csv.DictReader(io.StringIO(cf_txt)) if cf_txt else []:
        cf_latest = max(cf_latest, (r.get("reportDate") or "")[:10])
    bal_latest = ""
    for r in csv.DictReader(io.StringIO(bal_txt)) if bal_txt else []:
        bal_latest = max(bal_latest, (r.get("reportDate") or "")[:10])

    for c in cards:
        code = c["code"]
        ann = {a["y"]: a for a in (c.get("annual10") or [])}
        mc = c.get("mcap")

        # ---------------- balance
        by = bal_ann.get(code, {})
        byear = max(by) if by else None
        brow = by.get(byear) if byear is not None else None
        tpl = ((brow or {}).get("template") or "").strip()
        is_fin = tpl in FIN_TEMPLATES
        bal = {"available": bool(brow), "year": byear, "template": tpl or None, "is_fin": is_fin,
               "total_assets": None, "total_liab": None, "parent_equity": None, "monetary": None,
               "goodwill": None, "int_debt": None, "net_cash": None, "net_cash_to_mcap": None,
               "int_debt_ratio": None, "current_ratio": None, "goodwill_to_equity": None,
               "receivable_to_rev": None, "inventory_to_rev": None, "debt_zero_assumed": False}
        if brow:
            ta = _f(brow.get("TOTAL_ASSETS"))
            tl = _f(brow.get("TOTAL_LIABILITIES"))
            peq = _f(brow.get("TOTAL_PARENT_EQUITY"))
            cash = _f(brow.get("MONETARYFUNDS"))
            gw = _f(brow.get("GOODWILL"))
            parts = [_f(brow.get(k)) for k in ("SHORT_LOAN", "LONG_LOAN", "BOND_PAYABLE", "NONCURRENT_LIAB_1YEAR")]
            has_debt = any(x is not None for x in parts)
            debt = sum(x for x in parts if x is not None) if has_debt else None
            # 模板 G（一般工商业）四项有息负债均为空 = 报告未列示该科目（东财对 0 值行不返回）→ 按 0 计并标注；
            # 其他模板（银行/保险/券商）不推断，保持 None。
            zero_assumed = (not has_debt) and tpl == "G"
            if zero_assumed:
                debt = 0.0
            rev = (ann.get(byear) or {}).get("rev")
            bal.update({"total_assets": _yi(ta), "total_liab": _yi(tl), "parent_equity": _yi(peq),
                        "monetary": _yi(cash), "goodwill": _yi(gw), "int_debt": _yi(debt),
                        "debt_zero_assumed": zero_assumed})
            if not is_fin:
                nc = (cash - debt) if (cash is not None and debt is not None) else None
                ca, cl = _f(brow.get("TOTAL_CURRENT_ASSETS")), _f(brow.get("TOTAL_CURRENT_LIAB"))
                rec, inv = _f(brow.get("ACCOUNTS_RECE")), _f(brow.get("INVENTORY"))
                bal.update({
                    "net_cash": _yi(nc),
                    "net_cash_to_mcap": round(nc / 1e8 / mc * 100, 1) if (nc is not None and mc) else None,
                    "int_debt_ratio": round(debt / ta * 100, 1) if (debt is not None and ta) else None,
                    "current_ratio": round(ca / cl, 2) if (ca is not None and cl) else None,
                    "goodwill_to_equity": round(gw / peq * 100, 1) if (gw is not None and peq) else None,
                    "receivable_to_rev": round(rec / 1e8 / rev * 100, 1) if (rec is not None and rev) else None,
                    "inventory_to_rev": round(inv / 1e8 / rev * 100, 1) if (inv is not None and rev) else None,
                })
        c["balance"] = bal

        # ---------------- FCF
        cfy = cf_ann.get(code, {})
        cyear = max(cfy) if cfy else None
        crow = cfy.get(cyear) if cyear is not None else None
        cf_tpl = ((crow or {}).get("template") or "").strip()
        fin = is_fin or cf_tpl in FIN_TEMPLATES
        fcf = {"available": bool(crow), "year": cyear, "template": cf_tpl or None, "is_fin": fin,
               "applicable": bool(crow) and not fin, "ocf_fy": None, "capex_fy": None, "fcf_fy": None,
               "fcf_margin": None, "fcf_to_np": None, "fcf_yield": None, "capex_intensity": None,
               "years_used": 0, "fcf_5y_sum": None, "positive_years_5y": None, "short_history": False}
        if crow:
            ocf = _f(crow.get("NETCASH_OPERATE"))
            capex = _f(crow.get("CONSTRUCT_LONG_ASSET"))
            fcf.update({"ocf_fy": _yi(ocf), "capex_fy": _yi(capex)})
            a = ann.get(cyear) or {}
            rev, npf = a.get("rev"), a.get("np")
            if not fin and ocf is not None and capex is not None:
                f = ocf - capex
                fcf.update({
                    "fcf_fy": _yi(f),
                    "fcf_margin": round(f / 1e8 / rev * 100, 1) if rev else None,
                    "fcf_to_np": round(f / 1e8 / npf, 2) if (npf and npf > 0) else None,
                    "fcf_yield": round(f / 1e8 / mc * 100, 2) if mc else None,
                    "capex_intensity": round(capex / 1e8 / rev * 100, 1) if rev else None,
                })
                fy5 = []
                for y in sorted(cfy)[-5:]:
                    rr = cfy[y]
                    o, cp = _f(rr.get("NETCASH_OPERATE")), _f(rr.get("CONSTRUCT_LONG_ASSET"))
                    if o is not None and cp is not None:
                        fy5.append((o - cp) / 1e8)
                fcf.update({"years_used": len(fy5), "fcf_5y_sum": round(sum(fy5), 2),
                            "positive_years_5y": sum(1 for x in fy5 if x > 0), "short_history": len(fy5) < 5})
        c["fcf"] = fcf

    meta = {
        "name": "FCF 与资产负债（派生）",
        "source": "DSM _fin_cache/cashflow.csv + balance.csv（东财 datacenter 公开接口，L2）；年报口径（12-31，单位亿元）",
        "formula_fcf": "FCF = NETCASH_OPERATE − CONSTRUCT_LONG_ASSET；fcf_yield = FCF ÷ 总市值；fcf_margin = FCF ÷ 营收；capex_intensity = capex ÷ 营收",
        "formula_balance": "净现金 = 货币资金 − (短期借款+长期借款+应付债券+一年内到期非流动负债)；有息负债率 = 有息负债 ÷ 总资产；流动比率 = 流动资产 ÷ 流动负债；商誉/应收/存货相对归母净资产或营收",
        "financial_note": "银行/保险/券商（模板 B/I/S，10 家）FCF、净现金、流动比率不适用（capex 无经济含义、存款是负债），仅展示 OCF 与总资产/净资产/货币资金，不以 0 替代",
        "missing_note": "缺失字段显示「—」且不参与筛选；模板 G 四项有息负债原表均为空时视为 0（debt_zero_assumed，卡片注明）；近 5 年不足 5 个年报标 short_history，不按 0 补齐",
        "boundary": "仅用于研究复核与信息展示，不构成买卖建议、目标价或收益预测；未进入观企偏好分权重（偏好分仍为质量40/估值25/回报15/成长10/季报健康10）。",
        "coverage": {
            "cashflow_cards": sum(1 for c in cards if c["fcf"]["available"]),
            "fcf_applicable": sum(1 for c in cards if c["fcf"]["applicable"]),
            "balance_cards": sum(1 for c in cards if c["balance"]["available"]),
            "fin_cards": sum(1 for c in cards if c["balance"]["is_fin"]),
            "cf_latest": cf_latest or None, "bal_latest": bal_latest or None,
        },
    }
    return meta


def _impairment_part(loss, income):
    """减值损失（正 = 损失，负 = 转回）。东财同一笔减值只填一套：*_LOSS 损失为正 / *_INCOME 收益为正（损失为负）。"""
    if loss is not None:
        return loss
    if income is not None:
        return -income
    return None


def attach_income_risk(cards: list, inc_txt: str, sbc_txt: str) -> dict:
    """给每张卡挂 income / sbc 派生指标并返回 risk_meta。

    EBIT = TOTAL_PROFIT + 利息费用（非金融；利息费用优先 FE_INTEREST_EXPENSE = 财务费用—利息费用，
    缺失回退 INTEREST_EXPENSE）；利息保障 = EBIT ÷ 利息费用（利息费用 ≤ 0 或缺失 → None）。
    减值损失 = 资产减值损失 + 信用减值损失（损失为正；*_LOSS 优先，否则 −(*_INCOME)）。
    金融（模板 B/I/S）：EBIT/利息保障不适用（利息支出是金融业主营成本）；减值仍展示（银行信用减值=拨备计提）。
    SBC：来自 DSM `_fin_cache/sbc.csv`（年报 PDF 抽取；status=found 金额 / none=年报披露不适用 → 0 / unparsed=有提及未识别 → None）。
    """
    inc_ann = _annual_map(inc_txt)
    sbc_rows = {}
    if sbc_txt:
        for r in csv.DictReader(io.StringIO(sbc_txt)):
            sbc_rows[str(r.get("code", "")).zfill(6)] = r

    for c in cards:
        code = c["code"]
        is_fin = bool((c.get("balance") or {}).get("is_fin"))
        by = inc_ann.get(code, {})
        iy = max(by) if by else None
        irow = by.get(iy) if iy is not None else None
        inc = {"available": bool(irow), "year": iy,
               "template": ((irow or {}).get("template") or "").strip() or None,
               "is_fin": is_fin, "ebit_fy": None, "interest_fy": None, "interest_cover": None,
               "interest_basis": None, "asset_impairment_fy": None, "credit_impairment_fy": None,
               "impairment_fy": None, "impairment_to_np": None}
        if irow:
            a_loss = _impairment_part(_f(irow.get("ASSET_IMPAIRMENT_LOSS")),
                                      _f(irow.get("ASSET_IMPAIRMENT_INCOME")))
            c_loss = _impairment_part(_f(irow.get("CREDIT_IMPAIRMENT_LOSS")),
                                      _f(irow.get("CREDIT_IMPAIRMENT_INCOME")))
            parts = [x for x in (a_loss, c_loss) if x is not None]
            imp_yuan = sum(parts) if parts else None
            inc.update({"asset_impairment_fy": _yi(a_loss), "credit_impairment_fy": _yi(c_loss),
                        "impairment_fy": _yi(imp_yuan)})
            ann_y = next((a for a in (c.get("annual10") or []) if a["y"] == iy), None)
            npf = (ann_y or {}).get("np")
            if imp_yuan is not None and npf and npf > 0:
                inc["impairment_to_np"] = round(imp_yuan / 1e8 / npf * 100, 1)
            if not is_fin:
                fe_int, int_exp = _f(irow.get("FE_INTEREST_EXPENSE")), _f(irow.get("INTEREST_EXPENSE"))
                if fe_int is not None:
                    inte, ibasis = fe_int, "FE_INTEREST_EXPENSE"
                elif int_exp is not None:
                    inte, ibasis = int_exp, "INTEREST_EXPENSE"
                else:
                    inte, ibasis = None, None
                tp = _f(irow.get("TOTAL_PROFIT"))
                if inte is not None and tp is not None:
                    ebit = tp + inte
                    inc.update({"ebit_fy": _yi(ebit), "interest_fy": _yi(inte),
                                "interest_basis": ibasis,
                                "interest_cover": round(ebit / inte, 1) if inte > 0 else None})
        c["income"] = inc

        sr = sbc_rows.get(code)
        sbc = {"available": sr is not None, "year": None, "status": "missing",
               "amount_fy": None, "to_np": None, "source": None, "confidence": None}
        if sr:
            ys = str(sr.get("fiscal_year") or sr.get("report_year") or "").strip()
            st = (sr.get("status") or "").strip() or "missing"
            sbc.update({"year": int(ys) if ys.isdigit() else None, "status": st,
                        "source": (sr.get("source") or "").strip() or None,
                        "confidence": (sr.get("confidence") or "").strip() or None})
            amt = _f(sr.get("sbc_yuan"))
            if st == "found" and amt is not None:
                sbc["amount_fy"] = _yi(amt)
                ann_y = next((a for a in (c.get("annual10") or []) if a["y"] == sbc["year"]), None)
                npf = (ann_y or {}).get("np")
                if npf and npf > 0:
                    sbc["to_np"] = round(amt / 1e8 / npf * 100, 1)
            elif st == "none":
                sbc["amount_fy"] = 0.0
                sbc["to_np"] = 0.0
        c["sbc"] = sbc

    from collections import Counter
    sbc_stat = Counter(c["sbc"]["status"] for c in cards)
    meta = {
        "name": "利润表（EBIT/利息保障/减值）+ 股份支付 + 52 周回撤（派生）",
        "source": "DSM _fin_cache/income.csv（利润表年报，东财 datacenter L2）· _fin_cache/sbc.csv（2025 年报 PDF 抽取）· metrics 日线尾 250 根（52 周高低）",
        "formula_ebit": "EBIT = 利润总额 TOTAL_PROFIT + 利息费用（非金融优先 FE_INTEREST_EXPENSE 财务费用—利息费用，缺失回退 INTEREST_EXPENSE）；利息保障 = EBIT ÷ 利息费用（利息费用 ≤0 或缺失 → —）",
        "formula_impairment": "减值损失 = 资产减值损失 + 信用减值损失（损失为正；*_LOSS 损失为正 / *_INCOME 收益为正，东财只填一套）；减值/归母 = 减值损失 ÷ 归母净利润（归母 ≤0 → —）",
        "formula_sbc": "股份支付费用 = 2025 年报「股份支付」附注合计（权益结算 + 现金结算；按附近「单位：元/千元/万元/百万元」或页眉单位换算为元）；含负数为冲回；年报披露「不适用」记 0（status=none），有提及但未识别记 —（unparsed），缺 2025 年报记 —（missing）",
        "formula_52w": "52周最高/最低 = 日线尾 250 根 high_max / low_min；距52周高% = (最新收盘 ÷ 52周最高 − 1)×100（≤0，-30 表示回撤 30%）；不足 60 根日线为 —",
        "financial_note": "金融业（模板 B/I/S，10 家）EBIT/利息保障不适用（利息支出是主营成本）；减值照常展示（银行信用减值=拨备计提）；股份支付按年报实际披露展示",
        "boundary": "仅用于研究复核与信息展示，不构成买卖建议、目标价或收益预测；未进入观企偏好分权重（仍为质量40/估值25/回报15/成长10/季报健康10）；J 信号不参与。",
        "coverage": {
            "income_cards": sum(1 for c in cards if c["income"]["available"]),
            "ebit_cards": sum(1 for c in cards if c["income"]["interest_cover"] is not None),
            "impairment_cards": sum(1 for c in cards if c["income"]["impairment_fy"] is not None),
            "sbc_found": sbc_stat.get("found", 0), "sbc_none": sbc_stat.get("none", 0),
            "sbc_unparsed": sbc_stat.get("unparsed", 0), "sbc_missing": sbc_stat.get("missing", 0),
            "drawdown52_cards": sum(1 for c in cards if (c.get("drawdown52") or {}).get("available")),
        },
    }
    return meta


def build(offline: bool = False, as_of_override: str = "", out_html: Path | None = None,
          out_json: Path | None = None, dsm_run_url: str = "") -> dict:
    check_stale(PERIOD)  # 季报配置过期直接失败，不静默展示过期季报
    roster = load_roster()
    q3map = load_q3()
    facts = load_facts()
    cardmap = facts["cards"]

    #  DSM 最新采集日期：优先本地价格层 JSON 文件名，否则从远端 output 目录探测
    local_price = sorted((RS / "output/market_review").glob("价格层复核-*.json"))
    as_of = local_price[-1].name[len("价格层复核-"):-len(".json")] if local_price else "2026-12-25"
    dates = []
    if not offline:
        try:
            listing = json.loads(_http(f"https://api.github.com/repos/{DSM_REPO}/contents/output?ref=main",
                                       timeout=20, attempts=2).decode("utf-8"))
            dates = sorted([x["name"] for x in listing if isinstance(x, dict)
                            and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x.get("name", "")))], reverse=True)
        except Exception:  # noqa: BLE001
            pass
    dsm_date = as_of_override or (dates[0] if dates else as_of)
    if dsm_date not in dates and dates:
        dsm_date = dates[0]
    fund_txt, _ = dsm_csv("_fin_cache/fundamentals.csv", offline)
    div_txt, _ = dsm_csv("_fin_cache/dividends.csv", offline)
    metrics_txt, _ = dsm_csv(f"output/{dsm_date}/metrics_{dsm_date}.csv", offline)
    fund_rows = list(csv.DictReader(io.StringIO(fund_txt)))
    div_rows = list(csv.DictReader(io.StringIO(div_txt)))
    metrics_rows = list(csv.DictReader(io.StringIO(metrics_txt)))
    cf_txt = _dsm_csv_opt("_fin_cache/cashflow.csv", offline)
    bal_txt = _dsm_csv_opt("_fin_cache/balance.csv", offline)
    inc_txt = _dsm_csv_opt("_fin_cache/income.csv", offline)
    sbc_txt = _dsm_csv_opt("_fin_cache/sbc.csv", offline)

    by_code = defaultdict(list)
    for r in fund_rows:
        by_code[r["code"]].append(r)
    div_by_code = defaultdict(list)
    for r in div_rows:
        div_by_code[r["code"]].append(r)
    met_by_code = {str(r.get("代码", "")).zfill(6): r for r in metrics_rows}
    price_map, _ = load_price(as_of)

    # 年报：按财务年度合并 Q4 行 + 该年度全部分红（中期+年末）
    annual_by_code = {}
    for code, rows in by_code.items():
        q4 = {r["year"]: r for r in rows if r["quarter"] == "4" and _f(r["revenue"]) is not None}
        dps_y = defaultdict(float)
        yld_y = defaultdict(list)
        for d in div_by_code.get(code, []):
            yr = (d.get("reportDate") or "")[:4]
            v = _f(d.get("cashPs"))
            if yr.isdigit() and v:
                dps_y[yr] += v
                yv = _f(d.get("yieldAtEx"))
                if yv is not None:
                    yld_y[yr].append(yv)
        ann = []
        for y in sorted(q4, key=int):
            r = q4[y]
            rev = (_f(r["revenue"]) or 0) / 1e8
            npf = (_f(r["netProfit"]) or 0) / 1e8
            share = _f(r["totalShare"])
            dps = dps_y.get(y, 0.0)
            payout = (dps * share / (_f(r["netProfit"]) or 1) * 100) if (share and _f(r["netProfit"])) else None
            ann.append({
                "y": int(y), "rev": _round(rev, 2), "np": _round(npf, 2),
                "revYoY": _round(_f(r["yoyRev"]), 1), "npYoY": _round(_f(r["yoyNi"]), 1),
                "roe": _pct(_f(r["roe"])), "gm": _pct(_f(r["gpMargin"])),
                "dps": _round(dps, 4), "payout": _round(payout, 1),
                "yield": _round(sum(yld_y.get(y, [])) * 100, 2) if yld_y.get(y) else None,
            })
        annual_by_code[code] = ann

    # 最近 8 个报告期（按 statDate 倒序）
    quarters_by_code = {}
    for code, rows in by_code.items():
        valid = [r for r in rows if r.get("statDate") and _f(r["revenue"]) is not None]
        valid.sort(key=lambda r: r["statDate"], reverse=True)
        qs = []
        for r in valid[:8]:
            qs.append({
                "label": (r.get("reportName") or f"{r['year']}Q{r['quarter']}").replace("年报", "Q4"),
                "rev": _round((_f(r["revenue"]) or 0) / 1e8, 2),
                "np": _round((_f(r["netProfit"]) or 0) / 1e8, 2),
                "revYoY": _round(_f(r["yoyRev"]), 1), "npYoY": _round(_f(r["yoyNi"]), 1),
                "qRevYoY": _round(_f(r["qRevYoy"]), 1), "qNpYoY": _round(_f(r["qNpYoy"]), 1),
                "roe": _pct(_f(r["roe"])),
            })
        quarters_by_code[code] = qs

    dossier = facts.get("deye_dossier") or {}
    cards = []
    for idx, r in enumerate(roster, 1):
        code = r["代码"]
        core = parse_core_indicator(r.get("核心指标"))
        q = q3map.get(code, {})
        card = cardmap.get(code, {})
        kf = parse_key_facts(card.get("key_facts"))
        sm = card.get("screen_metrics") or {}
        for src, keys in ((kf, ("roe_min5", "roe_avg5", "roic_avg5", "netcash5", "gm2025")),
                          (sm, ("roe_min5", "roe_avg5", "roic_avg5", "netcash5"))):
            for k_name in keys:
                if core.get(k_name) is None and src.get(k_name) is not None:
                    core[k_name] = float(src[k_name])
        if core.get("payout2025") is None and kf.get("payout2025") is not None:
            core["payout2025"] = kf["payout2025"]
        if kf.get("payout2025") is None and sm.get("payout2025") is not None:
            kf["payout2025"] = float(sm["payout2025"])
        m = met_by_code.get(code, {})
        pr = price_map.get(code, {})
        jtag = pr.get("J信号") or ("中性" if _f(m.get("日线J")) is not None else "数据不足")
        ann = annual_by_code.get(code, [])
        a25 = next((a for a in reversed(ann) if a["y"] == 2025), None)
        if a25:
            if kf.get("payout2025") is None and a25.get("payout") is not None:
                kf["payout2025"] = a25["payout"]
            if a25.get("yield") is not None and sm.get("div_yield") is None:
                sm["div_yield"] = a25["yield"]
        ann10 = ann[-10:]
        ann5 = ann[-5:]
        dps5 = [a["dps"] for a in ann5 if a["dps"]]
        c_question = next((x["q"] for x in card.get("questions", []) if x.get("dim") == "C"), "")
        strength_parts = []
        if core.get("roe_avg5") is not None and core.get("roe_min5") is not None:
            strength_parts.append(f"5 年加权 ROE 均值 {core['roe_avg5']}%、最低 {core['roe_min5']}%")
        elif core.get("roe_avg5") is not None:
            strength_parts.append(f"5 年均 ROE {core['roe_avg5']}%")
        if core.get("roic_avg5") is not None:
            strength_parts.append(f"5 年均 ROIC {core['roic_avg5']}%")
        if core.get("netcash5") is not None:
            strength_parts.append(f"5 年累计净现比 {core['netcash5']}")
        if core.get("gm2025") is not None:
            strength_parts.append(f"2025 毛利率 {core['gm2025']}%")
        if kf.get("payout2025") is not None:
            strength_parts.append(f"2025 分红率 {kf['payout2025']}%")
        cards.append({
            "seq": int(r.get("序号") or idx),
            "code": code, "name": r["名称"], "group": r["分组"], "layer": r["层级"],
            "industry": r["行业"], "market": r["市场"],
            "drawdown52": {
                "high": _f(m.get("52周最高")), "low": _f(m.get("52周最低")),
                "off_high_pct": _f(m.get("距52周高%")),
                "available": any(_f(m.get(k)) is not None for k in ("52周最高", "52周最低", "距52周高%")),
            },
            "mcap": _f(r.get("总市值(亿)")), "pe": _f(r.get("PE_TTM")), "pb": _f(r.get("PB")),
            "q3": q.get("季报级别") or r.get(PERIOD["review_col"]) or "",
            "q3_trigger": q.get("触发项", ""),
            "q3_rev": q.get("Q3累计营收(亿)"), "q3_rev_yoy": q.get("Q3累计营收同比"),
            "q3_np": q.get("Q3累计归母(亿)"), "q3_np_yoy": q.get("Q3累计归母同比"),
            "core": core, "valuation": kf.get("valuation", ""), "pe_pct5": kf.get("pe_pct5"),
            "payout2025": kf.get("payout2025"), "div_yield": sm.get("div_yield"),
            "strength": "｜".join(strength_parts) or "暂无结构化核心指标",
            "verify_point": r.get("首要验证点", ""),
            "moat_question": c_question,
            "dossier": dossier if code == "605117" else None,
            "annual5": ann5, "annual10": ann10,
            "quarters": quarters_by_code.get(code, []),
            "div5_sum": _round(sum(dps5), 4) if dps5 else None,
            "has_fin": bool(ann),
            "d": _f(m.get("日线J")), "w": _f(m.get("周线J")), "mo": _f(m.get("月线J")),
            "jtag": jtag,
            "close": _f(m.get("最新价")),
            "signal_change": pr.get("信号变化", ""),
            "research_status": card.get("research_status", "已入总单"),
        })

    fcf_meta = attach_fcf_balance(cards, cf_txt, bal_txt)
    risk_meta = attach_income_risk(cards, inc_txt, sbc_txt)
    attach_draft_summary(cards)
    pref = compute_pref(cards)
    for c in cards:
        c["pref"] = pref[c["code"]]

    out = {
        "generated": time.strftime("%Y-%m-%d %H:%M", time.localtime()),
        "period": PERIOD["period"],
        "as_of": dsm_date, "price_as_of": as_of, "total": len(cards),
        "fin_covered": sum(1 for c in cards if c["has_fin"]),
        "dsm_run_url": dsm_run_url,
        "pref_meta": {
            "name": "观企偏好分", "scale": "0-100",
            "weights": PREF_WEIGHTS, "neutral": PREF_NEUTRAL,
            "dims": [{"key": k, "name": nm, "weight": PREF_WEIGHTS[k]} for k, nm in PREF_DIMS],
            "method": "各子项在 178 家名单内换算百分位（0-100，越高越靠前）；质量=ROE5年均值/5年最低/ROIC5年均值/5年累计净现比各1/4（金融不适用项记50中性并标注）；"
                      "估值=1/PE 55%+PE5年分位45%；股东回报=有效分红率（100%封顶）50%+股息率50%，分红率>100%时回报子分按50中性封顶（对齐高股息透支红旗）；成长=" + PERIOD["period"] + "营收同比50%+归母同比50%；"
                      "季报健康=绿100/黄55/红10；缺失子项记50中性并标注。J信号属价格层，独立展示、不计入。",
            "boundary": "仅用于研究复核顺序，不是买卖建议、目标价或收益预测。",
        },
        "fcf_meta": fcf_meta,
        "risk_meta": risk_meta,
        "cards": cards,
    }
    jpath = out_json or (HERE / "company_cards.json")
    hpath = out_html or (HERE / "index.html")
    jpath.parent.mkdir(parents=True, exist_ok=True)
    hpath.parent.mkdir(parents=True, exist_ok=True)
    jtext = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    # 同一份数据幂等：除 generated 外内容未变时沿用旧 generated，避免纯时间戳空提交
    if jpath.exists():
        try:
            old = json.loads(jpath.read_text(encoding="utf-8"))
            old_cmp = {k: v for k, v in old.items() if k != "generated"}
            new_cmp = {k: v for k, v in out.items() if k != "generated"}
            if old_cmp == new_cmp and old.get("generated"):
                out["generated"] = old["generated"]
                jtext = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
        except (ValueError, OSError):
            pass
    jpath.write_text(jtext, encoding="utf-8", newline="\n")
    mix_text = MIX_PATH.read_text(encoding="utf-8").strip() if MIX_PATH.exists() else "{}"
    # K 线自 v2.6.11 起按单股存于 data/kline/<code>.json，打开「技术面」时按需 fetch，不再内嵌首页
    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    html = (tpl.replace("__CARDS_JSON__", jtext.replace("</", "<\\/"))
               .replace("__MIX_JSON__", mix_text.replace("</", "<\\/"))
               .replace("__DIV_LINK__", dividend_link_html())
               .replace("__PERIOD__", PERIOD["period"]))
    hpath.write_text(html, encoding="utf-8", newline="\n")
    print(json.dumps({"total": out["total"], "fin_covered": out["fin_covered"],
                      "as_of": dsm_date, "mix_embedded": mix_text != "{}",
                      "kline_on_demand": True,
                      "html_bytes": len(html.encode("utf-8"))}, ensure_ascii=False))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--as-of", default="", help="DSM 采集日期 YYYY-MM-DD（由推送事件传入）")
    ap.add_argument("--out-html", default="")
    ap.add_argument("--out-json", default="")
    ap.add_argument("--dsm-run-url", default="")
    ap.add_argument("--export-facts", default="", help="导出远端仓库所需的精简卡片事实 JSON")
    args = ap.parse_args()
    if args.export_facts:
        all_cards = load_cards()
        slim = {code: {
            "name": c.get("name"), "key_facts": c.get("key_facts", []),
            "questions": [x for x in c.get("questions", []) if x.get("dim") == "C"],
            "screen_metrics": c.get("screen_metrics"),
            "research_status": c.get("research_status"),
        } for code, c in all_cards.items()}
        Path(args.export_facts).write_text(json.dumps({"cards": slim, "deye_dossier": deye_dossier()},
                                                        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(json.dumps({"exported_cards": len(slim), "deye_dossier": bool(deye_dossier())}, ensure_ascii=False))
    else:
        build(args.offline, args.as_of, Path(args.out_html) if args.out_html else None,
              Path(args.out_json) if args.out_json else None, args.dsm_run_url)
