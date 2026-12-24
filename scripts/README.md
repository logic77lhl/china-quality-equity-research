# scripts

三个核心脚本按顺序运行（仅标准库，Python 3.10+）。数据目录按快照冻结：`data/snapshots/<SNAPSHOT>/`。

```bash
# 1) 抓取估值历史 -> data/snapshots/<SNAPSHOT>/processed/valuation_pilot_final.json
SNAPSHOT=2026-12-24 python scripts/fetch_valuation_history.py --force

# 2) 抓取 2026Q3 实际 + 机构一致预期 -> data/snapshots/<SNAPSHOT>/raw/fund_forecast_raw.json
SNAPSHOT=2026-12-24 python scripts/fetch_fundamentals_forecast.py --force

# 3) 规则引擎（离线，读冻结输入）-> data/snapshots/<SNAPSHOT>/processed/valuation_v2_final.json
python scripts/compute_valuation_v2.py --snapshot 2026-12-24
```

注意：

- 抓取脚本默认写入 `2026-12-24` 快照；若目标文件已存在会**拒绝覆盖**，需追加 `--force` 或通过 `SNAPSHOT=YYYY-MM-DD` 指向新快照（新快照需先具备对应 `raw/` 筛选中间数据）。
- 接口为东方财富公开网页接口（非官方 SDK），字段/访问策略可能改动；参数 `RISK_FREE=1.52`（2026-12-23 中债 10Y）、`ERP=5.5`、`REQ` 写在各脚本中，跨期使用请同步更新。
- 抓取顺序：先 2) 再 1) 均可（输入互不依赖）；v2 计算必须在 1) 与 2) 之后。
