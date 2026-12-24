# -*- coding: utf-8 -*-
"""估值提醒规则引擎  v2.1.1（v2.1 冻结版）

输入（快照目录 data/snapshots/<snapshot>/）:
  processed/valuation_pilot_final.json   # 5 年 PE/PB 分位 + 股息率 + ROE/ROIC + 分红率（v1 结果）
  raw/fund_forecast_raw.json             # 2026Q3/2025 年报实际 + 机构一致预期原始返回

输出:
  processed/valuation_v2_final.json      # 估值 × 实际基本面 × 机构一致预期的分项与综合状态

v2.1 相对 2.0 的修正:
  1. 前瞻 PE 改为 price / EPS(预测)（2.0 用 PE-TTM × EPS_2025A / EPS_预测，隐含 TTM EPS=2025A EPS，错误）
  2. M 层（A 股漏网补录）要求回报明确为 7.5%（与 README 一致；2.0 缺 M 键默认成 7.0%）
  3. 机构一致预期启用条件增加 EPS1(2025A)>0 校验，避免 eps1 缺失时进入加权分支
  4. 去掉 `value or 0` 式取值（0 是有效数值，不能当缺失），改用显式 None 判断
  5. 综合标签改为中性分项式命名（去掉“双杀风险/勿追高/转弱预警”等行动化字样），并带 model_version 与 snapshot_id
  6. v2.1.1：无有效一致预期且估值偏低/实际不弱 → 估值偏低｜实际未转弱·预期覆盖不足；估值偏高且实际为降幅收窄/修复或低基数修复 → 估值偏高｜景气修复中
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

# ---- 全局参数（2026-12-23 中债 10 年期国债 1.52%）----
RISK_FREE = 1.52
ERP = 5.5
REQ = {'A': 6.5, 'B': 7.5, 'C': 6.5, 'D': 7.5, 'M': 7.5, 'O': 7.5}
DEFAULT_REQ = 7.0
MODEL_VERSION = 'v2.1.1'
DEFAULT_SNAPSHOT = '2026-12-24'

# 估值阈值（与 docs 一致）
PE_DEEP_PCT = 20.0
PE_CHEAP_PCT = 35.0
PB_CHEAP_PCT = 55.0
PE_HIGH_PCT = 75.0
PB_HIGH_PCT = 75.0
DEEP_SPREAD = 3.0
CHEAP_SPREAD = 1.5
EXPENSIVE_SPREAD = 0.5
EXPENSIVE_NEG_SPREAD = -2.5

# 中性综合标签（三个分项：估值 / 实际经营 / 预期，仅作规则摘要，不是买卖结论）
L_BLEND_OK = '估值偏低｜实际与预期未转弱'
L_FLAW = '估值偏低｜存在待核瑕疵'
L_FIXING = '估值偏低｜盈利修复中'
L_ACC = '估值合理｜盈利加速'
L_TRACK = '估值合理｜中性跟踪'
L_DIV = '估值合理｜扣非背离待核'
L_WEAK = '估值合理｜实际或预期转弱'
L_HIGH_WEAK = '估值偏高｜实际或预期走弱'
L_HIGH_FLAT = '估值偏高｜增长平淡'
L_HIGH_STRONG = '估值偏高｜景气仍强'
L_LOW_NOCONS = '估值偏低｜实际未转弱·预期覆盖不足'
L_HIGH_RECOVER = '估值偏高｜景气修复中'
L_OBS = '观察池｜不适用常规估值模型'
L_NA = '数据不足｜不适用'
ALL_LABELS = [L_BLEND_OK, L_FLAW, L_FIXING, L_ACC, L_TRACK, L_DIV, L_WEAK,
              L_HIGH_WEAK, L_HIGH_RECOVER, L_HIGH_FLAT, L_HIGH_STRONG, L_LOW_NOCONS, L_OBS, L_NA]


def to_float(v: Any) -> float | None:
    if v is None or v == '' or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def fwd_pe(price: float | None, eps: float | None) -> float | None:
    """前瞻 PE = 股价 / 预测 EPS（不是 PE-TTM × EPS 比值）。"""
    if price is None or eps is None or eps <= 0 or price <= 0:
        return None
    return round(price / eps, 2)


def classify_fund(rev_y: float | None, np_y: float | None, kc_y: float | None, fy_np_y: float | None):
    """2026Q3 实际经营状态 → (fund_status, lowbase, divergence)。"""
    lowbase = fy_np_y is not None and fy_np_y <= -30
    divergence = (np_y is not None and kc_y is not None and np_y > 0 and kc_y < -10 and (np_y - kc_y) > 15)
    if rev_y is None or np_y is None:
        return '数据缺失', lowbase, divergence
    if np_y <= -15 and rev_y < 0:
        return '承压/恶化', lowbase, divergence
    if lowbase and np_y > 0:
        return '低基数修复', lowbase, divergence
    if fy_np_y is not None and fy_np_y <= -15 and np_y > fy_np_y + 15:
        return '降幅收窄/修复', lowbase, divergence
    if np_y >= 15 and rev_y >= 0:
        return '加速' + ('（扣非背离）' if divergence else ''), lowbase, divergence
    if np_y >= 0 and rev_y >= 0:
        return '稳健' + ('（扣非背离）' if divergence else ''), lowbase, divergence
    if np_y > -8 and rev_y >= -5:
        return '平稳/微降', lowbase, divergence
    return '减速/承压', lowbase, divergence


def consensus_metrics(orgs: int, eps1: float | None, eps2: float | None, eps3: float | None):
    """机构一致预期指标 → dict。启用条件：覆盖机构>=3 且 EPS1/EPS2/EPS3 均 > 0。"""
    has_cons = bool(orgs >= 3 and eps1 is not None and eps2 is not None and eps3 is not None
                    and eps1 > 0 and eps2 > 0 and eps3 > 0)
    if not has_cons:
        return {'has_cons': False, 'g_f26': None, 'g_cons2': None}
    g_f26 = round((eps2 / eps1 - 1) * 100, 1)
    g_cons2 = round(((eps3 / eps1) ** 0.5 - 1) * 100, 1)
    return {'has_cons': True, 'g_f26': g_f26, 'g_cons2': g_cons2}


def classify_expectation(has_cons: bool, g_f26: float | None, g_cons2: float | None,
                         g2cmp: float | None, np_y: float | None, fund: str, lowbase: bool) -> str:
    if not has_cons:
        return '覆盖不足（不参与预期加权）'
    gap = (np_y - g_f26) if (np_y is not None and g_f26 is not None) else None
    if lowbase or fund.startswith('低基数修复'):
        if g_f26 is not None and g_f26 <= -8:
            return '预期下修（盈利预测负增长）'
        if g_f26 is not None and g_f26 > 20:
            return '低基数修复·预期弹性大（参考性弱）'
        return '预期稳健'
    if (g_f26 is not None and g_f26 <= -8) or (g_cons2 is not None and g_cons2 <= -3):
        return '预期下修（盈利预测负增长）'
    if gap is not None and gap <= -12 and (g_f26 if g_f26 is not None else 0) < 20:
        return '兑现压力（Q3落后全年预期）'
    if g2cmp is not None and g_cons2 is not None and g_cons2 >= g2cmp + 5:
        return '预期高于历史（偏乐观）'
    if g2cmp is not None and g_cons2 is not None and g_cons2 <= g2cmp - 5:
        return '预期低于历史（更保守）'
    return '预期稳健'


def classify_valuation(tier: str, pe_ttm: float | None, pe_pct: float | None, pb_pct: float | None,
                       spread: float, is_bank: bool):
    """相对分位 + 绝对回报利差 → (估值状态, 分歧提示)。"""
    if tier == 'O':
        return '观察池（不触发）', ''
    if pe_ttm is None or pe_ttm <= 0 or pe_pct is None:
        return '不适用', ''
    deep = ((pe_pct <= PE_DEEP_PCT) or (is_bank and pb_pct is not None and pb_pct <= PE_DEEP_PCT)) and spread >= DEEP_SPREAD
    cheap = (pe_pct <= PE_CHEAP_PCT) and (pb_pct is None or pb_pct <= PB_CHEAP_PCT) and spread >= CHEAP_SPREAD
    expensive = ((pe_pct >= PE_HIGH_PCT or (pb_pct is not None and pb_pct >= PB_HIGH_PCT)) and spread <= EXPENSIVE_SPREAD) or (spread <= EXPENSIVE_NEG_SPREAD)
    if deep:
        st = '深度偏低'
    elif cheap:
        st = '偏低'
    elif expensive:
        st = '偏高'
    else:
        st = '合理'
    conflict = ''
    if st == '合理':
        if pe_pct >= 75 and spread >= 2.0:
            conflict = '分歧：历史分位偏高但绝对回报仍足（需核盈利/股本跳变）'
        elif pe_pct <= 25 and spread <= -1.5:
            conflict = '分歧：历史分位偏低但绝对回报不足（防价值陷阱）'
    return st, conflict


def combine_alert(tier: str, val_st: str, fund: str, exp: str, divergence: bool, has_cons: bool = True) -> str:
    """把估值状态、实际经营状态、预期状态合成为中性标签（不构成买卖结论）。

    v2.1.1 边界语义：
      - 估值偏低 + 实际不差但无有效一致预期（覆盖<3家或EPS非正）→ L_LOW_NOCONS，
        不声称“预期未转弱”（未覆盖就不做预期判断）。
      - 估值偏高 + 实际处于“降幅收窄/修复”或“低基数修复” → L_HIGH_RECOVER（景气修复中），
        不归入“景气仍强”。
    """
    if tier == 'O':
        return L_OBS
    exp_down = exp.startswith('预期下修') or exp.startswith('兑现压力')
    weak_fund = fund in ('承压/恶化', '减速/承压')
    bad_fund = fund == '承压/恶化'
    if val_st in ('深度偏低', '偏低'):
        if bad_fund or weak_fund or exp_down or divergence:
            return L_FLAW
        if fund in ('低基数修复', '降幅收窄/修复'):
            return L_FIXING
        if not has_cons:
            return L_LOW_NOCONS
        return L_BLEND_OK
    if val_st == '偏高':
        if weak_fund or exp_down:
            return L_HIGH_WEAK
        if fund in ('降幅收窄/修复', '低基数修复'):
            return L_HIGH_RECOVER
        if fund == '平稳/微降' or exp.startswith('预期低于历史'):
            return L_HIGH_FLAT
        return L_HIGH_STRONG
    if val_st == '合理':
        if exp_down or weak_fund:
            return L_WEAK
        if divergence:
            return L_DIV
        if fund == '加速':
            return L_ACC
        return L_TRACK
    return L_NA


def compute_all(records: list[dict], consensus: dict, actuals: dict, snapshot_id: str = DEFAULT_SNAPSHOT) -> list[dict]:
    """纯函数：输入 v1 结果 + 一致预期/实际原始数据，输出 v2 全量结果（不联网）。"""
    out = []
    for x in records:
        if 'error' in x:
            out.append(x)
            continue
        c = x['code']
        f = consensus.get(c) or {}
        a = actuals.get(c) or {}
        q = a.get('q3_2026') or {}
        fy = a.get('fy_2025') or {}

        rev_y = to_float(q.get('TOTALOPERATEREVETZ'))
        np_y = to_float(q.get('PARENTNETPROFITTZ'))
        kc_y = to_float(q.get('KCFJCXSYJLRTZ'))
        gm_q3 = to_float(q.get('XSMLL'))
        np_raw = to_float(q.get('PARENTNETPROFIT'))
        np_ytd_yi = round(np_raw / 1e8, 1) if np_raw is not None else None
        fy_np_y = to_float(fy.get('PARENTNETPROFITTZ'))
        fy_rev_y = to_float(fy.get('TOTALOPERATEREVETZ'))

        orgs = int(f.get('RATING_ORG_NUM') or 0) if f else 0
        buy = int(f.get('RATING_BUY_NUM') or 0) if f else 0
        add = int(f.get('RATING_ADD_NUM') or 0) if f else 0
        neu = int(f.get('RATING_NEUTRAL_NUM') or 0) if f else 0
        red = int(f.get('RATING_REDUCE_NUM') or 0) if f else 0
        sale = int(f.get('RATING_SALE_NUM') or 0) if f else 0
        eps1, eps2, eps3, eps4 = (to_float(f.get(k)) for k in ('EPS1', 'EPS2', 'EPS3', 'EPS4'))
        # 统一先按输出精度（2 位小数）落值，再算增速/前瞻 PE/PEG，保证表内数字可直接复算
        eps1 = None if eps1 is None else round(eps1, 2)
        eps2 = None if eps2 is None else round(eps2, 2)
        eps3 = None if eps3 is None else round(eps3, 2)
        eps4 = None if eps4 is None else round(eps4, 2)
        tp_min = to_float(f.get('DEC_AIMPRICEMIN')) if f else None
        tp_max = to_float(f.get('DEC_AIMPRICEMAX')) if f else None

        cm = consensus_metrics(orgs, eps1, eps2, eps3)
        has_cons = cm['has_cons']
        g_f26, g_cons2 = cm['g_f26'], cm['g_cons2']
        price = to_float(x.get('price'))
        fwd26 = fwd_pe(price, eps2) if has_cons else None
        fwd27 = fwd_pe(price, eps3) if has_cons else None
        peg = round(fwd26 / g_cons2, 2) if (fwd26 is not None and g_cons2 is not None and g_cons2 > 0) else None

        fund, lowbase, divergence = classify_fund(rev_y, np_y, kc_y, fy_np_y)

        g2_raw = to_float(x.get('g2_hist_cagr'))
        g1 = to_float(x.get('g1_sustainable'))
        g1 = g1 if g1 is not None else 0.0
        g2c = clamp(g2_raw if g2_raw is not None else g1, -5.0, 15.0)
        exp = classify_expectation(has_cons, g_f26, g_cons2, g2c if g2_raw is not None else None, np_y, fund, lowbase)

        cons_note = ''
        if has_cons and g_cons2 is not None:
            gc = g_cons2
            if g2_raw is not None and gc > g2c + 8:
                gc_used = g2c + 8
                cons_note = f'机构预测高于历史{gc - g2c:.1f}pp，按历史+8pp打折使用'
            else:
                gc_used = gc
            gc_used = clamp(gc_used, -10.0, 25.0)
            g_b2 = round(0.25 * g1 + 0.25 * g2c + 0.50 * gc_used, 2)
        else:
            g_b2 = round(0.5 * g1 + 0.5 * g2c, 2)
        if x['tier'] == 'D':
            g_b2 = min(g_b2, 8.0)
        div_yield = to_float(x.get('div_yield_ttm'))
        div_yield = div_yield if div_yield is not None else 0.0
        r2 = round(div_yield + g_b2, 2)
        r_req = REQ.get(x['tier'], DEFAULT_REQ)
        spread2 = round(r2 - r_req, 2)

        val_st, conflict = classify_valuation(
            x['tier'], to_float(x.get('pe_ttm')), to_float(x.get('pe_pct5y')), to_float(x.get('pb_pct5y')),
            spread2, bool(x.get('is_bank')),
        )
        combined = combine_alert(x['tier'], val_st, fund, exp, divergence, has_cons=has_cons)
        flags = []
        if divergence:
            flags.append('扣非背离')
        if lowbase:
            flags.append('2025低基数')

        row = dict(x)
        row.update({
            'model_version': MODEL_VERSION,
            'snapshot_id': snapshot_id,
            'rev_yoy_q3': None if rev_y is None else round(rev_y, 1),
            'np_yoy_q3': None if np_y is None else round(np_y, 1),
            'kc_yoy_q3': None if kc_y is None else round(kc_y, 1),
            'gm_q3': None if gm_q3 is None else round(gm_q3, 1),
            'np_ytd_q3_yi': np_ytd_yi,
            'fy_np_yoy': None if fy_np_y is None else round(fy_np_y, 1),
            'fy_rev_yoy': None if fy_rev_y is None else round(fy_rev_y, 1),
            'orgs': orgs, 'buy': buy, 'add': add, 'neu': neu, 'reduce': red, 'sale': sale,
            'eps1': None if eps1 is None else round(eps1, 2),
            'eps2': None if eps2 is None else round(eps2, 2),
            'eps3': None if eps3 is None else round(eps3, 2),
            'eps4': None if eps4 is None else round(eps4, 2),
            'g_f26': g_f26, 'g_cons2': g_cons2,
            'fwd_pe26': fwd26, 'fwd_pe27': fwd27, 'peg_fwd': peg,
            'tp_min': tp_min, 'tp_max': tp_max, 'has_cons': has_cons,
            'fund_status': fund, 'expect_status': exp,
            'g_blend2': g_b2, 'r2': r2, 'r_req': r_req, 'spread2': spread2,
            'val_status2': val_st, 'conflict2': conflict, 'combined': combined,
            'flags': '；'.join(flags), 'cons_note': cons_note,
        })
        out.append(row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--snapshot', default=os.environ.get('SNAPSHOT', DEFAULT_SNAPSHOT),
                    help='snapshot directory name under data/snapshots/ (default: 2026-12-24)')
    args = ap.parse_args()
    base = Path(__file__).resolve().parents[1]
    snap_dir = base / 'data' / 'snapshots' / args.snapshot
    v1_path = snap_dir / 'processed' / 'valuation_pilot_final.json'
    fc_path = snap_dir / 'raw' / 'fund_forecast_raw.json'
    out_path = snap_dir / 'processed' / 'valuation_v2_final.json'
    records = json.loads(v1_path.read_text(encoding='utf-8'))
    ff = json.loads(fc_path.read_text(encoding='utf-8'))
    out = compute_all(records, ff.get('consensus', {}), ff.get('actuals', {}), snapshot_id=args.snapshot)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    from collections import Counter
    print('snapshot:', args.snapshot, 'rows:', len(out))
    print('combined:', dict(Counter(x.get('combined') for x in out)))
    print('wrote:', out_path)


if __name__ == '__main__':
    main()
