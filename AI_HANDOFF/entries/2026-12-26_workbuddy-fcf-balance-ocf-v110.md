# FCF 与资产负债卡片派生（v2.6.0）+ 高股息 v1.1.0 改用现金流量表实际 OCF

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261226-fcf-ocf-v110` |
| 起止时间 | 2026-12-26 23:23 ～ 23:31（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | 未逐笔记录 / unknown |
| 设备标签 / 环境 | 原工作机 PC-Windows |
| 证据依据 | commits `7b5a5a6f`（v2.6.0）、`841a84b4` + `5992b9aa`（v1.1.0）、`5e5a20ce`（CI 生成）、CHANGELOG v2.6.0 / v1.1.0、本地 `research-system/docs/FCF与Balance扩采计划-v1.0-2026-12-26.md` 与 v1.1 差异清单、memory `2026-12-26.md` 续8 |
| 涉及仓库 | `daily-stock-metrics`（cashflow / balance 补抓与 `--refresh` 接入）、`china-quality-equity-research`（卡片与规则） |
| 任务状态 | 已完成并上线 |

## 1. 用户意图与一次重要纠偏
- 用户先要求「把 FCF 和 balance 也补上，先出个扩采计划」，随后选择「按默认执行先跑 P1」，并在本地阶段追问「目的是什么啊 我们不是已经上线了吗」「P2–P4 一起做了，但我是说参考人家去思考吧」——意思是**别只在本地做半拉子计划文档，直接上线进线上产物，并且参考外部框架思路做扩展**。后续 AI 也应注意：用户偏好直接交付可用的线上结果，而不是堆中间方案文档。

## 2. 数据源侧（DSM）
- 新增 `fetch_cashflow.py`（抓 OCF `NETCASH_OPERATE` 与购建长期资产 `CONSTRUCT_LONG_ASSET`，178/178 家 8,850 行现金流年报、OCF/capex 0 缺失）并接入 `run_all.py` 第 3 组（`--refresh`，与 balance 同组串行写 `_fin_cache`，无事可做 0 请求）；`balance.csv` 补齐 4 家北交所后达 9,537 行、448/448 码。
- `run_all.py` 中非关键步骤（非 `CRITICAL="A股"`）失败只 warning 不阻塞部署，数据完整性由 `gate.py` 裁决。

## 3. FCF 与资产负债卡片（v2.6.0，commit `7b5a5a6f`）
- 每张卡挂 `fcf` / `balance` 与顶层 `fcf_meta`：
  - `FCF = NETCASH_OPERATE − CONSTRUCT_LONG_ASSET`（不扣并购）；净现金 = 货币资金 −（短借+长借+应付债券+一年内到期非流动负债）。
  - 金融 10 家（7 银行+3 保险，模板 B/I/S）`applicable=false`：FCF、净现金、流动比率置 None 不以 0 替代，只展示 OCF、总资产、归母净资产、货币资金。
  - 模板 G 四项有息负债原表全空时按 0 计并标 `debt_zero_assumed`（5 家：300033 同花顺、002690 美亚光电、002884 凌霄泵业、603173 福斯达、688336 三生国健）。
- 覆盖：适用 168 家、FCF>0 **152** 家（独立筛选标签，不进偏好分）、净现金>0 **124** 家；快照时 FCF 为负 16 家。新增 `test_07_fcf_balance_contract`（仓库 7 tests OK），本地 `test_dividend_review` 与 pytest 后续到 104 项。

## 4. 高股息 v1.1.0（commits `841a84b4` + 补推 `5992b9aa`）
- 只换口径不换规则：5 年 OCF 覆盖的分子从「估算 `cfoToNp × netProfit`」改为 **现金流量表年度实际 `NETCASH_OPERATE`**（缺某年才回退估算，记 `ocf_basis` = actual / mixed / est，CSV 加「OCF口径」列）。所有阈值/否决/主锚/排序不动。
- 结果：168 家非金融全部 `actual`（5/5 年报）；**178 家中仅 1 家等级变化**——`301128` 强瑞技术 `D → B2 far`（覆盖 0.58 → 0.65 上穿 V1 0.6 线，待解项 `ocf_cover_weak` + `q3_yellow`）；V1 否决 3→2（余 688213 思特威 -2.65、301200 大族数控 0.56）；分布从 `1/44/90/13/30` 变为 **`1/44/91/13/29`**。
- 顺带修口径 bug：V1 里「5 年 OCF ≤ 0」改看未舍入原值 `ocf_raw`，不再用四舍五入到 0.1 亿的展示值（避免小额 OCF 被误判 ≤0）。
- 差异清单：`pipeline/research-system/docs/高股息规则v1.1-实际OCF-差异清单-2026-12-26.md`。

## 5. 踩坑（极值得后来者记住）
- `_gh_push_files.py` 第一版 `tree_map` 只对批内 sha 去重：**内容相同的第二个文件路径（如 `output/...` 与 `本期交付/` 下内容完全相同的副本）被当成重复 blob 跳过且没写进 tree**，导致 `841a84b4` 推上去漏了 `本期交付/` 4 个文件，随后补推 `5992b9aa` 修复脚本（拉远端 recursive tree 对比；相同内容可复用 blob sha，但每个路径都必须写 tree entry）。**以后推「生成目录 + 本期交付副本」必须核对远端 tree 里副本路径确实存在。**
- CI 对应 run：`5e5a20ce7b` 为 v2.6.0 后 CI 提交；`5992b9aa` 推送后 dispatch `51968544979` 成功 → CI `e79d57d84d`。
