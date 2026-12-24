# scripts

三个核心脚本按顺序运行（仅标准库，Python 3.10+）：

1. `fetch_valuation_history.py` → 拉 105 只 A 股近 5 年日频 PE-TTM/PB-MRQ，算历史分位、预期回报 R v1、spread，写 `data/processed/valuation_pilot_A.json`
2. `fetch_fundamentals_forecast.py` → 拉 2026Q3/2025 年报实际同比 + 机构一致预期（`RPT_WEB_RESPREDICT`），写 `data/raw/fund_forecast_raw.json`
3. `compute_valuation_v2.py` → 合并生成 11 类综合提醒，写 `data/processed/valuation_v2_final.json`

注意：接口为东方财富公开网页接口（非官方 SDK），字段或访问策略可能变动；无风险利率参数（10Y 国债 1.52%，2026-12-23）写在脚本内，如跨期使用请同步更新。
