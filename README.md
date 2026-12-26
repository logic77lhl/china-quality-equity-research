# 观企 · 本季度交付

**打开 [index.html](index.html) 就够了。** 一页看清本季状态、变化与下一步；所有当期交付物集中在 [`本期交付/`](本期交付/)。

## 怎么用（3 步）

1. 打开 `index.html` → 点「先看本季变化与待办」。
2. 按待办清单（红灯 15 个交易日内）回原始披露核对；勾选与核对结论只存本机浏览器，**不写证据台账、不改 `verified`**。
3. 需要深研时，从同页进入「研究队列工作台」或「P1 深研任务卡」。

## 怎么按季度一次性更新

双击 `本期交付/季度更新.cmd`（或运行 `python research-system/scripts/quarterly_update.py --period <报告期>`）。

- 一条命令串起：季报复核 → 价格层 KDJ-J → 估值提醒 2.2 → P1 增补卡/队列 → 工作台 → 本季变化与待办 → 入口页。
- 当期报告期、日期、截止日、路径全部在 `research-system/config/periods.json`，**不改任何 `.py`**。
- 全成功才切换：先快照既有产物，任一步失败自动回滚；重复运行结果幂等。
- 结束自动打印本季计数与下一步待办清单。

## 两层并列，不叠加

| 层 | 回答什么 | 规则 |
| --- | --- | --- |
| 财报层（季度） | 季报三色：绿 / 黄 / 红 | `research-system/config/review_rules.json` v1.0.0 |
| 价格层（周/季随刷新） | 只看 KDJ 的 J 值（日/周/月） | `research-system/config/market_review_rules.json` v2.0.0 |

年度复核（轨道资格）独立运行；月线/周线的红黄绿已撤掉。唯一交叉提示：三周期共振超卖且季报红 → 优先核对。

**边界**：`J 超卖 ≠ 买点`；下跌趋势中 J 可钝化。不输出买卖建议、目标价，不自动改研究结论与证据台账。书中阈值（25x/16x/2:1 等）仅作问句与反方。

## 冻结红线

- 146 张初筛任务卡（A股 104 + 港股 19 + 美股 23）+ 增补 59 张 P1 = 205 张，A–H 八维、S1–S4 证据分级不变。
- `data/evidence.jsonl` 10 条、`verified=0`；人工签认台账不存在、`total_signed=0`。
- 不 commit / push；两个正式仓库 `github_repo/china-quality-equity-research` 与 `github_repo/daily-stock-metrics` 保持原状。

历史脚本、原始数据与旧版页面全部保存在 `_archive/`，产线与输出在 `research-system/`。
