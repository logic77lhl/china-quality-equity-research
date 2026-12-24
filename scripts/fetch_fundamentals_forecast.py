# -*- coding: utf-8 -*-
"""Step 2/3 (snapshot-aware): 拉取 105 只 A 股 2026Q3/2025 年报实际增速（东财 RPT_F10_FINANCE_MAINFINADATA）
与机构一致预期（东财 RPT_WEB_RESPREDICT：EPS 2025A-2028E、覆盖机构数、评级家数、目标价区间）。
"""
import json, urllib.request, urllib.parse, ssl, time, os, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

base = Path(__file__).resolve().parents[1]
SNAPSHOT = os.environ.get('SNAPSHOT', '2026-12-24')
RAW_DIR = base / 'data' / 'snapshots' / SNAPSHOT / 'raw'
RAW_DIR.mkdir(parents=True, exist_ok=True)
ctx = ssl.create_default_context()
H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', 'Referer': 'https://data.eastmoney.com/'}

def getj(u, tries=4, timeout=15):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=timeout, context=ctx) as r:
                return json.loads(r.read().decode('utf-8-sig'))
        except Exception:
            time.sleep(0.3*(i+1))
    return None

def fetch_dc(report, filt, cols='ALL', size=20):
    q = {'reportName': report, 'columns': cols, 'filter': filt, 'pageNumber': 1, 'pageSize': size}
    return getj('https://datacenter-web.eastmoney.com/api/data/v1/get?' + urllib.parse.urlencode(q))

# codes from master A rows
import csv
raw = list(csv.reader(open(base / 'docs' / '02-company-universe' / '中国企业研究总单-完整版.csv', encoding='utf-8-sig')))[1:]
codes = []
for r in raw:
    if r[1] == 'A股':
        c = r[4].split('.')[0]
        if c not in codes: codes.append(c)
print('A codes:', len(codes))

# 1. consensus RPT_WEB_RESPREDICT
FC_COLS = 'SECURITY_CODE,SECURITY_NAME_ABBR,RATING_ORG_NUM,RATING_BUY_NUM,RATING_ADD_NUM,RATING_NEUTRAL_NUM,RATING_REDUCE_NUM,RATING_SALE_NUM,RATING_LONG_NUM,YEAR1,YEAR_MARK1,EPS1,YEAR2,YEAR_MARK2,EPS2,YEAR3,YEAR_MARK3,EPS3,YEAR4,YEAR_MARK4,EPS4,DEC_AIMPRICEMAX,DEC_AIMPRICEMIN'
consensus = {}
def fc_one(c):
    d = fetch_dc('RPT_WEB_RESPREDICT', f'(SECURITY_CODE="{c}")', cols=FC_COLS, size=2)
    if d and d.get('result') and d['result']['data']:
        return c, d['result']['data'][0]
    return c, None

t0 = time.time()
with ThreadPoolExecutor(max_workers=10) as ex:
    for c, row in ex.map(fc_one, codes):
        consensus[c] = row
print('consensus fetched', sum(1 for v in consensus.values() if v), 'in', round(time.time()-t0,1),'s')

# 2. latest actuals: 2026-09-30 YTD & 2025-12-31 annual
MC_COLS = 'SECURITY_CODE,SECURITY_NAME_ABBR,REPORT_DATE,REPORT_TYPE,TOTALOPERATEREVE,TOTALOPERATEREVETZ,PARENTNETPROFIT,PARENTNETPROFITTZ,KCFJCXSYJLR,KCFJCXSYJLRTZ,XSMLL,ROEJQ,XSJLL,ZCFZL,NETCASH_OPERATE_PK'
actuals = {}
def act_one(c):
    secu = c + ('.SH' if c.startswith('6') else '.SZ')
    d = fetch_dc('RPT_F10_FINANCE_MAINFINADATA', f'(SECUCODE="{secu}")', cols=MC_COLS, size=12)
    if d and d.get('result') and d['result']['data']:
        rows = d['result']['data']
        # sort by report date desc (API default usually desc but sort explicitly)
        rows = sorted(rows, key=lambda x: x.get('REPORT_DATE') or '', reverse=True)
        pick = {}
        for r in rows:
            dt = (r.get('REPORT_DATE') or '')[:10]
            if dt == '2026-09-30' and 'q3_2026' not in pick: pick['q3_2026'] = r
            if dt == '2025-12-31' and 'fy_2025' not in pick: pick['fy_2025'] = r
            if dt == '2026-06-30' and 'h1_2026' not in pick: pick['h1_2026'] = r
            if dt == '2025-09-30' and 'q3_2025' not in pick: pick['q3_2025'] = r
        return c, pick
    return c, {}

t0 = time.time()
with ThreadPoolExecutor(max_workers=10) as ex:
    for c, pick in ex.map(act_one, codes):
        actuals[c] = pick
print('actuals fetched in', round(time.time()-t0,1),'s; with q3_2026:', sum(1 for v in actuals.values() if 'q3_2026' in v), 'no q3:', [c for c,v in actuals.items() if 'q3_2026' not in v][:15])

out_path = RAW_DIR / 'fund_forecast_raw.json'
if out_path.exists() and '--force' not in sys.argv:
    raise SystemExit(f"拒绝覆盖已发布快照: {out_path}\n如确需重抓，请使用新的 SNAPSHOT 环境变量或追加 --force。")
out_path.write_text(json.dumps({'consensus': consensus, 'actuals': actuals}, ensure_ascii=False, indent=2), encoding='utf-8')

# quick check sample
for c in ['600519','300750','300760','000333','000651','000858','600036','601838']:
    a = actuals.get(c, {}); f = consensus.get(c)
    q = a.get('q3_2026', {}); fy = a.get('fy_2025', {})
    print('---', c, f and f.get('SECURITY_NAME_ABBR'), 'Q3 rev_yoy', q.get('TOTALOPERATEREVETZ'), 'np_yoy', q.get('PARENTNETPROFITTZ'), 'KC_yoy', q.get('KCFJCXSYJLRTZ'), 'gm', q.get('XSMLL'), '20 25 FY np_yoy', fy.get('PARENTNETPROFITTZ'))
    if f: print('   orgs', f.get('RATING_ORG_NUM'), 'buy/add/neu/red/sell', f.get('RATING_BUY_NUM'), f.get('RATING_ADD_NUM'), f.get('RATING_NEUTRAL_NUM'), f.get('RATING_REDUCE_NUM'), f.get('RATING_SALE_NUM'), 'EPS', [f.get(f'EPS{i}') for i in (1,2,3,4)], 'TP', f.get('DEC_AIMPRICEMIN'), f.get('DEC_AIMPRICEMAX'))
