# -*- coding: utf-8 -*-
"""Step 3/3: 估值 × 基本面 × 机构一致预期 v2.0 规则引擎。
输入 data/processed/valuation_pilot_A.json + data/raw/fund_forecast_raw.json，
输出 data/processed/valuation_v2_final.json（含 11 类综合提醒）。
"""
import json
from pathlib import Path
from collections import Counter

base = Path(__file__).resolve().parents[1]
V = json.load(open(base / 'data' / 'processed' / 'valuation_pilot_A.json', encoding='utf-8'))
FF = json.load(open(base / 'data' / 'raw' / 'fund_forecast_raw.json', encoding='utf-8'))
cons, acts = FF['consensus'], FF['actuals']

def num(v):
    try:
        return float(v) if v is not None else None
    except Exception:
        return None

out = []
for x in V:
    c = x['code']
    f = cons.get(c) or {}
    a = acts.get(c) or {}
    q = a.get('q3_2026') or {}
    fy = a.get('fy_2025') or {}
    rev_y = num(q.get('TOTALOPERATEREVETZ'))
    np_y = num(q.get('PARENTNETPROFITTZ'))
    kc_y = num(q.get('KCFJCXSYJLRTZ'))
    gm_q3 = num(q.get('XSMLL'))
    np_ytd_yi = round((num(q.get('PARENTNETPROFIT')) or 0)/1e8, 1) if q.get('PARENTNETPROFIT') else None
    fy_np_y = num(fy.get('PARENTNETPROFITTZ'))
    fy_rev_y = num(fy.get('TOTALOPERATEREVETZ'))
    # consensus
    orgs = int(f.get('RATING_ORG_NUM') or 0) if f else 0
    buy = int(f.get('RATING_BUY_NUM') or 0) if f else 0
    add = int(f.get('RATING_ADD_NUM') or 0) if f else 0
    neu = int(f.get('RATING_NEUTRAL_NUM') or 0) if f else 0
    red = int(f.get('RATING_REDUCE_NUM') or 0) if f else 0
    sale = int(f.get('RATING_SALE_NUM') or 0) if f else 0
    eps1 = num(f.get('EPS1')); eps2 = num(f.get('EPS2')); eps3 = num(f.get('EPS3')); eps4 = num(f.get('EPS4'))
    tp_min = num(f.get('DEC_AIMPRICEMIN')) if f else None
    tp_max = num(f.get('DEC_AIMPRICEMAX')) if f else None
    has_cons = orgs >= 3 and eps2 and eps3 and eps2 > 0 and eps3 > 0
    g_f26 = None; g_cons2 = None; fwd_pe26 = None; fwd_pe27 = None; peg = None
    if has_cons:
        pe = x['pe_ttm']; price = x['price']
        if pe and eps2: fwd_pe26 = round(pe * (eps1/eps2), 2) if (eps1 and eps1 > 0) else round(price/eps2, 2) if price else None
        fwd_pe27 = round(pe * (eps1/eps3), 2) if (eps1 and eps1 > 0) else round(price/eps3, 2) if price else None
        if eps1 and eps1 > 0:
            g_f26 = round((eps2/eps1 - 1)*100, 1)
            g_cons2 = round(((eps3/eps1)**0.5 - 1)*100, 1)
        elif eps4 and eps4 > 0:
            g_f26 = None
            g_cons2 = round(((eps4/eps3)**(1/2) - 1)*100, 1) if eps3 > 0 else None
        if fwd_pe26 and g_cons2 and g_cons2 > 0:
            peg = round(fwd_pe26/g_cons2, 2)
    # base status from actuals
    lowbase = fy_np_y is not None and fy_np_y <= -30
    divergence = (np_y is not None and kc_y is not None and np_y > 0 and kc_y < -10 and (np_y - kc_y) > 15)
    if rev_y is None or np_y is None:
        fund = '数据缺失'
    elif np_y <= -15 and rev_y < 0:
        fund = '承压/恶化'
    elif lowbase and np_y > 0:
        fund = '低基数修复'
    elif fy_np_y is not None and fy_np_y <= -15 and np_y > fy_np_y + 15:
        fund = '降幅收窄/修复'
    elif np_y >= 15 and rev_y >= 0:
        fund = '加速' + ('（扣非背离）' if divergence else '')
    elif np_y >= 0 and rev_y >= 0:
        fund = '稳健' + ('（扣非背离）' if divergence else '')
    elif np_y > -8 and rev_y >= -5:
        fund = '平稳/微降'
    else:
        fund = '减速/承压'
    # expectation status
    g2 = x.get('g2_hist_cagr')
    g2cmp = max(-5.0, min(15.0, g2)) if g2 is not None else None
    if not has_cons:
        exp = '覆盖不足（不参与预期加权）'
    else:
        gap = (np_y - g_f26) if (np_y is not None and g_f26 is not None) else None
        if lowbase or fund.startswith('低基数修复'):
            if g_f26 is not None and g_f26 <= -8: exp = '预期下修（盈利预测负增长）'
            elif g_f26 is not None and g_f26 > 20: exp = '低基数修复·预期弹性大（参考性弱）'
            else: exp = '预期稳健'
        elif (g_f26 is not None and g_f26 <= -8) or (g_cons2 is not None and g_cons2 <= -3):
            exp = '预期下修（盈利预测负增长）'
        elif gap is not None and gap <= -12 and (g_f26 or 0) < 20:
            exp = '兑现压力（Q3落后全年预期）'
        elif g2cmp is not None and g_cons2 is not None and g_cons2 >= g2cmp + 5:
            exp = '预期高于历史（偏乐观）'
        elif g2cmp is not None and g_cons2 is not None and g_cons2 <= g2cmp - 5:
            exp = '预期低于历史（更保守）'
        else:
            exp = '预期稳健'
    # blend g
    g1 = x['g1_sustainable']; g2c = g2 if g2 is not None else g1
    g2c = max(-5.0, min(15.0, g2c))
    cons_note = ''
    if has_cons and g_cons2 is not None:
        gc = g_cons2
        # sanity cap: don't let consensus exceed realized history by > 8pp when history available
        if g2 is not None and gc > g2c + 8:
            gc_used = g2c + 8; cons_note = f'机构预测高于历史{gc - g2c:.1f}pp，按历史+8pp打折使用'
        else:
            gc_used = gc
        gc_used = max(-10.0, min(25.0, gc_used))
        g_b2 = round(0.25*g1 + 0.25*g2c + 0.50*gc_used, 2)
    else:
        g_b2 = round(0.5*g1 + 0.5*g2c, 2)
    if x['tier'] == 'D':
        g_b2 = min(g_b2, 8.0)
    r2 = round(x['div_yield_ttm'] + g_b2, 2)
    spread2 = round(r2 - x['r_req'], 2)
    # reclassify valuation with new spread
    if x['tier'] == 'O':
        val_st = '观察池（不触发）'
    elif x['pe_ttm'] is None or x['pe_ttm'] <= 0 or x['pe_pct5y'] is None:
        val_st = '不适用'
    else:
        pe_pct, pb_pct = x['pe_pct5y'], x['pb_pct5y']
        bank = x['is_bank']
        deep = ((pe_pct <= 20) or (bank and pb_pct is not None and pb_pct <= 20)) and spread2 >= 3.0
        cheap = pe_pct <= 35 and (pb_pct is None or pb_pct <= 55) and spread2 >= 1.5
        expensive = ((pe_pct >= 75 or (pb_pct is not None and pb_pct >= 75)) and spread2 <= 0.5) or spread2 <= -2.5
        val_st = '深度偏低' if deep else ('偏低' if cheap else ('偏高' if expensive else '合理'))
    conflict = ''
    if val_st == '合理':
        if x['pe_pct5y'] >= 75 and spread2 >= 2.0: conflict = '分歧：历史分位高但绝对回报仍足（核盈利/股本跳变）'
        elif x['pe_pct5y'] <= 25 and spread2 <= -1.5: conflict = '分歧：历史分位低但绝对回报不足（防价值陷阱）'
    # combined alert
    weak_fund = fund in ('承压/恶化', '减速/承压')
    exp_down = exp.startswith('预期下修') or exp.startswith('兑现压力')
    bad_fund = fund == '承压/恶化'
    if x['tier'] == 'O':
        comb = '观察池·不触发常规提醒'
    elif val_st in ('深度偏低', '偏低'):
        if bad_fund or weak_fund or exp_down or divergence:
            comb = '便宜但有瑕疵·先验证基本面/预期'
        elif fund in ('低基数修复', '降幅收窄/修复'):
            comb = '估值偏低·基本面修复中（非加速）'
        else:
            comb = '估值偏低·基本面/预期配合'
    elif val_st == '偏高':
        if weak_fund or exp_down:
            comb = '高估值+基本面/预期走弱·双杀风险'
        elif fund in ('平稳/微降',) or exp.startswith('预期低于历史'):
            comb = '偏高但增长平淡·勿追高/审视'
        else:
            comb = '偏贵但景气仍强·勿追高'
    elif val_st == '合理':
        if exp_down or weak_fund:
            comb = '合理但基本面/预期承压·转弱预警'
        elif fund == '加速' and not exp_down:
            comb = '合理·盈利加速（估值消化中）' + ('（扣非背离待核）' if divergence else '')
        elif divergence:
            comb = '合理跟踪（扣非背离待核）'
        else:
            comb = '合理跟踪'
    else:
        comb = '不适用'
    extra = []
    if divergence: extra.append('扣非背离')
    if lowbase: extra.append('2025低基数')
    note_new = '；'.join(extra)
    out.append({**x, 'rev_yoy_q3': None if rev_y is None else round(rev_y,1), 'np_yoy_q3': None if np_y is None else round(np_y,1),
                'kc_yoy_q3': None if kc_y is None else round(kc_y,1), 'np_ytd_q3_yi': np_ytd_yi, 'gm_q3': None if gm_q3 is None else round(gm_q3,1),
                'fy_np_yoy': None if fy_np_y is None else round(fy_np_y,1), 'fy_rev_yoy': None if fy_rev_y is None else round(fy_rev_y,1),
                'orgs': orgs, 'buy': buy, 'add': add, 'neu': neu, 'reduce': red, 'sale': sale,
                'eps1': round(eps1,2) if eps1 else None, 'eps2': round(eps2,2) if eps2 else None, 'eps3': round(eps3,2) if eps3 else None, 'eps4': round(eps4,2) if eps4 else None,
                'g_f26': g_f26, 'g_cons2': g_cons2, 'fwd_pe26': fwd_pe26, 'fwd_pe27': fwd_pe27, 'peg_fwd': peg,
                'tp_min': tp_min, 'tp_max': tp_max, 'has_cons': has_cons,
                'fund_status': fund, 'expect_status': exp, 'g_blend2': g_b2, 'r2': r2, 'spread2': spread2,
                'val_status2': val_st, 'conflict2': conflict, 'combined': comb, 'flags': note_new, 'cons_note': cons_note})

json.dump(out, open(base / 'data' / 'processed' / 'valuation_v2_final.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('total:', len(out))
print('val_status2:', Counter(x['val_status2'] for x in out))
print('fund_status:', Counter(x['fund_status'] for x in out))
print('expect:', Counter(x['expect_status'] for x in out))
print('combined:', Counter(x['combined'] for x in out))
print('no consensus:', [x['name'] for x in out if not x['has_cons']])
for c in ['300750','600519','000651','000333','000858','000895','601088','600036','603288','300760','605499','603605']:
    x = next(z for z in out if z['code']==c)
    print('\n', x['name'], c, '| Q3 rev/np/kc:', x['rev_yoy_q3'], x['np_yoy_q3'], x['kc_yoy_q3'], '| FY25 np:', x['fy_np_yoy'], '| orgs:', x['orgs'], 'buy/add/neu:', x['buy'], x['add'], x['neu'],
          '| EPS 1-4:', x['eps1'], x['eps2'], x['eps3'], x['eps4'], '| g_f26/g_cons2:', x['g_f26'], x['g_cons2'], '| fwdPE26/27/PEG:', x['fwd_pe26'], x['fwd_pe27'], x['peg_fwd'],
          '\n   fund:', x['fund_status'], '| exp:', x['expect_status'], '| g_blend2:', x['g_blend2'], 'R2:', x['r2'], 'spread2:', x['spread2'], '| val2:', x['val_status2'], '| combined:', x['combined'], x['conflict2'])
