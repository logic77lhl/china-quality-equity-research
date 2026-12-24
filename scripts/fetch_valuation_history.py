# -*- coding: utf-8 -*-
"""Step 1/3 (snapshot-aware): 拉取 105 只 A 股近 5 年日频 PE/PB（东财 RPT_VALUEANALYSIS_DET），
计算 PE/PB 5 年分位、v1 预期回报 R、利差与初步估值状态。
数据来源：东方财富公开接口；无风险利率采用 2026-12-23 中债 10 年期国债 1.52%。
"""
import json, urllib.request, urllib.parse, ssl, time, csv, math, os, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from collections import Counter

base = Path(__file__).resolve().parents[1]
SNAPSHOT = os.environ.get('SNAPSHOT', '2026-12-24')
SNAP_DIR = base / 'data' / 'snapshots' / SNAPSHOT
RAW_DIR = SNAP_DIR / 'raw'
PROC_DIR = SNAP_DIR / 'processed'
PROC_DIR.mkdir(parents=True, exist_ok=True)
ctx = ssl.create_default_context()
H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', 'Referer': 'https://data.eastmoney.com/'}

def get_json(url, tries=4, timeout=20):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=timeout, context=ctx) as r:
                return json.loads(r.read().decode('utf-8-sig'))
        except Exception:
            time.sleep(0.3*(i+1))
    return None

def fetch_val(code, start='2021-12-23'):
    rows = []
    page = 1
    while page <= 5:
        q = {'reportName':'RPT_VALUEANALYSIS_DET',
             'columns':'SECURITY_CODE,TRADE_DATE,PE_TTM,PB_MRQ,CLOSE_PRICE,TOTAL_MARKET_CAP',
             'filter':f'(SECURITY_CODE="{code}")(TRADE_DATE>=\'{start}\')',
             'pageNumber':page,'pageSize':500,'sortColumns':'TRADE_DATE','sortTypes':'1'}
        u = 'https://datacenter-web.eastmoney.com/api/data/v1/get?' + urllib.parse.urlencode(q)
        d = get_json(u)
        if not d or not d.get('result'): break
        data = d['result']['data'] or []
        rows.extend(data)
        if page >= d['result']['pages']: break
        page += 1
    return code, rows

# ---- assemble A-share universe (105 rows from master) ----
master = json.load(open(PROC_DIR / 'master_rows.json', encoding='utf-8')) if (PROC_DIR / 'master_rows.json').exists() else None
if master is None:
    # rebuild from master CSV
    raw = list(csv.reader(open(base / 'docs' / '02-company-universe' / '中国企业研究总单-完整版.csv', encoding='utf-8-sig')))[1:]
    master = []
    for r in raw:
        if r[1] == 'A股':
            code = r[4].split('.')[0]
            master.append({'seq': r[0], 'section': r[2], 'name': r[3], 'code': code, 'mkt': r[5], 'industry': r[6], 'valuation': r[8], 'note': r[9]})

# fundamentals lookup from saved sources
M = json.load(open(RAW_DIR / 'all_metrics_M.json', encoding='utf-8'))
final_list = json.load(open(RAW_DIR / 'final_list_for_html.json', encoding='utf-8'))['list']
final_by = {r['code']: r for r in final_list}
redchip = {r['code']: r for r in json.load(open(RAW_DIR / 'redchip_a.json', encoding='utf-8'))}
screen_fin = json.load(open(RAW_DIR / 'screen_full.json', encoding='utf-8'))['fin']
# redchip fin refetch (3 codes) to get 2021-2025 NP series for CAGR
def fetch_fin_series(secu):
    q = {'reportName':'RPT_F10_FINANCE_MAINFINADATA','columns':'SECURITY_CODE,REPORT_DATE,PARENTNETPROFIT','filter':f'(SECUCODE="{secu}")','pageNumber':1,'pageSize':40}
    u = 'https://datacenter-web.eastmoney.com/api/data/v1/get?' + urllib.parse.urlencode(q)
    d = get_json(u)
    return d['result']['data'] if (d and d.get('result')) else []
redchip_fin = {}
for c in ['600941','601728','600938']:
    secu = c + '.SH'
    redchip_fin[c] = fetch_fin_series(secu)

def np_cagr_from_rows(rows):
    by = {}
    for r in rows:
        dt = (r.get('REPORT_DATE') or '')[:10]
        if dt in ('2021-12-31','2025-12-31'):
            by[dt] = r.get('PARENTNETPROFIT')
    if by.get('2021-12-31') and by.get('2025-12-31') and by['2021-12-31']>0 and by['2025-12-31']>0:
        g = ((by['2025-12-31']/by['2021-12-31'])**(1/4)-1)*100
        return g
    return None

# ---- fetch 5y valuation history per code ----
codes = [r['code'] for r in master]
val_hist = {}
t0 = time.time()
with ThreadPoolExecutor(max_workers=8) as ex:
    futs = [ex.submit(fetch_val, c) for c in codes]
    done = 0
    for f in as_completed(futs):
        c, rows = f.result()
        val_hist[c] = rows
        done += 1
        if done % 20 == 0: print('val fetched', done, '/', len(codes), round(time.time()-t0,1),'s', flush=True)

# ---- compute metrics ----
def pct_rank(series_sorted, x):
    # share of historical positive obs <= current x
    import bisect
    if not series_sorted: return None
    i = bisect.bisect_right(series_sorted, x)
    return round(i / len(series_sorted) * 100, 1)

REQ = {'A': 6.5, 'B': 7.5, 'C': 6.5, 'D': 7.5, 'M': 7.5, 'O': 7.5}  # M 层补录：7.5%（与 README 一致；2.0 曾漏键默认 7.0%）
def tier_of(section):
    if 'A 核心' in section: return 'A'
    if 'B 细分' in section: return 'B'
    if 'C 永续' in section: return 'C'
    if 'D 金融' in section: return 'D'
    if 'O 专项' in section: return 'O'
    return 'M'  # missing

out = []
for r in master:
    c = r['code']
    rows = val_hist.get(c) or []
    if not rows:
        out.append({'code': c, 'error': 'no valuation history'}); continue
    # sort by date ensure
    rows = sorted(rows, key=lambda x: x.get('TRADE_DATE') or '')
    latest = rows[-1]
    # current values prefer latest history row
    pe = latest.get('PE_TTM'); pb = latest.get('PB_MRQ'); mcap = latest.get('TOTAL_MARKET_CAP'); px = latest.get('CLOSE_PRICE')
    pe_hist = sorted([x['PE_TTM'] for x in rows if x.get('PE_TTM') is not None and x['PE_TTM'] > 0 and x['PE_TTM'] < 500])
    pb_hist = sorted([x['PB_MRQ'] for x in rows if x.get('PB_MRQ') is not None and x['PB_MRQ'] > 0])
    pe_pct = pct_rank(pe_hist, pe) if (pe is not None and pe > 0) else None
    pb_pct = pct_rank(pb_hist, pb) if (pb is not None and pb > 0) else None
    def q(arr, p):
        if not arr: return None
        k = (len(arr)-1)*p
        f = int(k); c2 = min(f+1, len(arr)-1)
        return round(arr[f] + (arr[c2]-arr[f])*(k-f), 1)
    # fundamentals
    t = tier_of(r['section'])
    if t != 'M':
        f = final_by[c]
        roe_avg = f['roe_avg5']; roe_min = f['roe_min5']; roic_avg = f.get('roic_avg5'); payout = f.get('payout25'); yld = f.get('yield_ttm'); ncfo = f.get('ncfo_np5')
        np_series = (screen_fin.get(c) or {}).get('rows') if isinstance(screen_fin.get(c), dict) else None
        # LICO? screen_fin structure from screen_full.json = {code: rows(list)} check
        if c in screen_fin and isinstance(screen_fin[c], list): np_series = screen_fin[c]
        g2 = np_cagr_from_rows(np_series) if np_series else None
    else:
        if c in redchip:
            rr = redchip[c]
            roe_avg, roe_min, roic_avg, payout, yld, ncfo = rr['roe_avg5'], rr['roe_min5'], rr['roic_avg5'], rr['payout25'], rr['yield_ttm'], rr['ncfo_np5']
            g2 = np_cagr_from_rows(redchip_fin.get(c, []))
        else:
            m = M.get(c)
            if not m:
                out.append({'code': c, 'error': 'no fundamentals'}); continue
            roe_avg, roe_min, roic_avg, payout, yld, ncfo = m['roe_avg5'], m['roe_min5'], m.get('roic_avg5'), m.get('payout25'), m.get('yield_ttm'), m.get('ncfo_np5')
            g2 = np_cagr_from_rows((screen_fin.get(c) or []) if isinstance(screen_fin.get(c), list) else [])
    if roe_avg is None or payout is None or yld is None:
        out.append({'code': c, 'error': 'missing fund fields', 'roe_avg': roe_avg, 'payout': payout, 'yld': yld}); continue
    # growth anchors
    g1 = max(0.0, min(roe_avg * max(0.0, 1 - payout/100.0), 15.0))
    if g2 is None: g2c = g1
    else: g2c = max(-5.0, min(g2, 15.0))
    g_mid = round(0.5*(g1 + g2c), 2)
    if t == 'D': g_mid = min(g_mid, 8.0)   # 金融扩张受资本约束
    r_mid = round(yld + g_mid, 2)
    r_req = REQ.get(t, 7.0)
    spread = round(r_mid - r_req, 2)
    # status
    is_bank = ('银行' in r['industry'])
    is_cycle = (t == 'O')
    if pe is None or pe <= 0 or pe_pct is None:
        status = '数据失真(PE≤0/极高)'
    elif is_cycle:
        status = '周期/观察(需正常化)'
    else:
        cheap = (pe_pct <= 35 and (pb_pct is None or pb_pct <= 55) and spread >= 1.5)
        very_cheap = ((pe_pct <= 20 or (is_bank and pb_pct is not None and pb_pct <= 20)) and spread >= 3.0)
        expensive = ((pe_pct >= 75 or (pb_pct is not None and pb_pct >= 75)) and spread <= 0.5) or spread <= -2.5
        if very_cheap: status = '深度偏低'
        elif cheap: status = '偏低'
        elif expensive: status = '偏高'
        else: status = '合理'
    out.append({
        'seq': r['seq'], 'section': r['section'], 'tier': t, 'name': r['name'], 'code': c, 'mkt': r['mkt'], 'industry': r['industry'],
        'price': px, 'pe_ttm': round(pe,2) if pe is not None else None, 'pe_pct5y': pe_pct, 'pe_med5y': q(pe_hist,0.5), 'pe_p10': q(pe_hist,0.1), 'pe_p90': q(pe_hist,0.9),
        'pb_mrq': round(pb,2) if pb is not None else None, 'pb_pct5y': pb_pct,
        'mcap_yi': round(mcap/1e8,0) if mcap else None,
        'roe_avg5': roe_avg, 'roe_min5': roe_min, 'roic_avg5': roic_avg, 'payout25': payout, 'div_yield_ttm': yld, 'ncfo_np5': ncfo,
        'g1_sustainable': round(g1,2), 'g2_hist_cagr': (round(g2,1) if g2 is not None else None), 'g_used': g_mid,
        'r_mid': r_mid, 'r_req': r_req, 'spread_pp': spread, 'status': status, 'is_bank': is_bank,
        'n_hist_days': len(rows), 'hist_start': (rows[0].get('TRADE_DATE') or '')[:10], 'hist_end': (rows[-1].get('TRADE_DATE') or '')[:10],
        'val': r['valuation'], 'note': r['note']
    })

valid = [x for x in out if 'error' not in x]
print('total', len(out), 'valid', len(valid), 'errors', [x for x in out if 'error' in x][:10])
print('status counts:', Counter(x['status'] for x in valid))
for st in ['深度偏低','偏低','合理','偏高','数据失真(PE≤0/极高)','周期/观察(需正常化)']:
    sub = [x for x in valid if x['status']==st]
    print('\n==', st, len(sub), '==')
    for x in sorted(sub, key=lambda z: (z['pe_pct5y'] if z['pe_pct5y'] is not None else 999)):
        print(f"{x['name']} {x['code']} [{x['tier']}] PE={x['pe_ttm']} 分位={x['pe_pct5y']}% PB={x['pb_mrq']}({x['pb_pct5y']}%) 息率={x['div_yield_ttm']}% g={x['g_used']} R={x['r_mid']}% req={x['r_req']} spread={x['spread_pp']} 市值={x['mcap_yi']:.0f}亿")

out_path = PROC_DIR / 'valuation_pilot_final.json'
if out_path.exists() and '--force' not in sys.argv:
    raise SystemExit(f"拒绝覆盖已发布快照: {out_path}\n如确需重抓，请使用新的 SNAPSHOT 环境变量或追加 --force。")
out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print('\nsaved valuation_pilot_A.json')
