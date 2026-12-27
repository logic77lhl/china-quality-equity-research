# 高股息规则 v1.2.0：7 个红旗待解项（只落 B2）与隐含要求回报率对照

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261227-dividend-v120` |
| 起止时间 | 2026-12-27 08:31（北京时间，UTC 00:31 提交） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | 该轮会话模型未逐笔记录（同日后续 09 点后新会话为 Kimi-K3.2-Flash） |
| 设备标签 / 环境 | 原工作机 PC-Windows |
| 证据依据 | commit `6f17e39b`、CI `9bef08b0`、CHANGELOG v2.6.2、远端规则 JSON v1.2.0、`pipeline/research-system/docs/高股息规则v1.2-红旗层-差异清单-2026-12-27.md`、memory `2026-12-26.md` 续9 |
| 涉及仓库 | `logic77lhl/china-quality-equity-research`（Public） |
| 任务状态 | 已完成并上线（当前线上生效的高股息规则版本） |

## 1. 用户意图
- 用户再贴一份外部「高股息参考」文本，要求参考别人思路补红旗层，但保持既有体系稳定、可解释、能逐项验证。执行原则：只加待解项红旗与派生/对照列，**不新增 D 否决、不改阈值/主锚/排序**，J 仍不参与。

## 2. 规则改动（v1.1.0 → v1.2.0）
- 新增 7 个 flags（全部落 B2 待解项，`main` 配置里每项可 `enabled=false` 单独禁用）：
  - `payout_90_100` 分红率 90–100%（**13** 家，不与 `payout_over_100` 重叠）；
  - `fcf_yield_below_div` 非金融 FCF 收益率 < FY2025 股息率（**56** 家）；
  - `ocf_below_div_latest` 非金融 2025 单年 OCF ÷ 当年分红 < 1.0（**14** 家，与 `fcf_yield_below_div` 重叠的 14 家全部重叠）；
  - `profit_negative` 2025 归母 ≤ 0（**0** 家）；
  - `leverage_high` 有息负债/归母 >100%（**9** 家）；
  - `goodwill_high` 商誉/归母 >30%（**4** 家）；
  - `working_capital_high` (应收+存货)/营收 >60%（**19** 家）；
  - 金融 10 家不适用后四项与现金流项。
- 新红旗覆盖 **82** 家（1 个 58 家 / 2 个 16 家 / ≥3 个 8 家）。
- 新增派生列：`ocf_cover_fy`、`fcf_payout_fy_pct`、`dps_cv_5y`（175 非空）、`dps_cagr_5y_pct`（138 非空）、`net_debt_to_equity_pct`、`g_used_pct`、`implied_return_pct`、`implied_spread_pp`；CSV 同步加 8 列中文表头。
- 隐含要求回报率：`r = 主锚股息率 ×(1+g) + g`，`g = clamp(5 年实施 DPS CAGR, 0, 3%)`、强周期 `g=0`；只与估值提醒 `r_req%`（核心 6.5 / 其他 7.5，105 家）对照：176 家可算、105 家可比、**82 家** `implied_below_req`。**明确标注不是目标价。**

## 3. 影响分布与敏感度（已核）
- 分布从 `1/44/91/13/29` 变为 **`A 0 / B1 23（near 4 / far 19）/ B2 113（near 16）/ C 13 / D 29`**；`ocf_basis` 仍 `actual 168`，V1/V3/V4/V0 计数不变，主锚 ≥6% 仍 12 家（9 家 B2 near、3 家 D：000568、002555、920029）。
- 22 家等级变化：`600398` 海澜之家 `A → B2 near`（分红率 90.9% 单旗 `payout_90_100`），21 家 `B1 → B2`（含 000895 双汇发展、603855 华荣股份两家 B1 near）；B1 near 从 6 降到 4（华域汽车 5.98、吉比特 5.81、洪城环境 5.07、中国国贸 5.04）。
- 单旗禁用敏感度（用于证明每个旗都在按设计工作）：全禁回 `1/44/91/13/29`；禁 `payout_90_100` → `1/24/111/13/29`；禁 `fcf_yield_below_div` → `0/28/108/13/29`；禁 `leverage_high` → `0/26/110/13/29`；禁 `working_capital_high` → `0/25/111/13/29`。
- B2 ≥3 个红旗的 8 家：三全食品、大族数控、宇通客车、片仔癀、中国核电、华荣股份（4 个）、思特威、纽威数控。

## 4. 测试、推送与线上验收
- 本地 `research-system/tests/test_dividend_review.py` 14 项（新增 `test_07c_red_flags_derived_implied`），全套 pytest **105 passed**；仓库 `test_06` 升 v1.2.0，仓库 **7 tests OK**。
- 推 15 文件（`_gh_push_files.py`）`e79d57d8 → 6f17e39b`（含 `pipeline/research-system/docs/` 差异清单、规则/引擎/模板、四件套与本期交付副本、测试、README/CHANGELOG、根 README）；dispatch `daily-delivery.yml` run `52031930996` success → CI `9bef08b0`。
- 线上验收：index 200、`本期交付/高股息介入观察-2026-12-26.html` 200（rule 1.2.0、178 行、分布 0/23/113/13/29）、CSV 200（85,539 bytes，179 行含表头）、远端规则 JSON 1.2.0。
- 产物留档：本地 v1.0.0 留档 `research-system/output/dividend_review_v100/`、v1.1.0 留档 `_v110/`（只在本地，未推公开仓）。
