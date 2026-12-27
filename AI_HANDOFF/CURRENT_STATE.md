# CURRENT_STATE — 当前真实状态快照（新 AI 开工第一份必读）

> 最后核对时间：**2026-12-27 10:10（北京时间）**，核对基准：公开仓远端 `main` `ec47e273`（含本次 v2.6.4 交接建设前的状态）+ DSM 远端 `2e84283` + 私有仓远端 `ff1afe6` 与本地工作区实测。
> **注意时效**：本文件描述的是写入时刻的状态。如果你看到的日期已晚于 2026-12-28，52 周回撤覆盖数等每日指标请以 `data/company_cards.json` 实测和 `registry.json` 最新条目为准，并顺手更新本节。

## 1. 一句话现状
公开仓已是「观企 · 公司卡片目录」工作台（v2.6.3 已上线，本次交接建设升为 **v2.6.4**）：178 家卡片 + 观企偏好分 + FCF/资产负债 + 利息保障/减值/SBC/52周回撤派生 + 高股息 A/B1/B2/C/D 介入复核（规则 v1.2.0），数据由 DSM 每交易日 16:35 采集后自动推送构建并部署 GitHub Pages。老的 v2.1.1 估值雷达仓库结构保留在 tag `v2.1.1`（`f95f65a`）。

## 2. 版本与规则一览（改规则必须同步这里与测试）

| 项目 | 当前版本 / 配置 | 关键口径与基线数字 | 校验位置 |
|---|---|---|---|
| 观企仓库版本（CHANGELOG） | **v2.6.4**（2026-12-27） | 上一业务版本 v2.6.3（income/SBC/52周卡片派生） | `CHANGELOG.md` |
| 观企偏好分 | 质量 40 / 估值 25 / 股东回报 15 / 成长 10 / 季报健康 10（%） | 178 家内百分位加权，缺失 50 中性，**J 不进分** | `pref_meta` / `test_05` |
| 价格层规则 `market_review_rules.json` | **v2.0.0** | KDJ(9,3,3)、`min_bars=120`；日 J<20 超卖 / J<0 共振新低 / J>80 超买；无月线周线红黄绿 | `test_01` / `test_02` |
| 季报三色规则 `review_rules.json` | **v1.0.0**（本次已补入公开仓 `pipeline/research-system/config/`） | 红：ST/累计归母≤-30%/单季亏损/单季同比≤-50%；黄：累计归母≤-10% 等 8 项 | `output/periodic_review/季报复核-2026Q3.json` |
| 高股息规则 `dividend_review_rules.json` | **v1.2.0** | **A 0 / B1 23（near 4 / far 19）/ B2 113（near 16）/ C 13 / D 29**；`ocf_basis={"actual":168}`；`implied_below_req=82`；V1=2（688213、301200） | `test_06` / `dividend_review.py` |

## 3. 冻结红线实测（2026-12-27 在干净克隆上核对）
- 证据台账 `pipeline/research-system/data/evidence.jsonl`：**10 行，verified 全为 0**；`evidence_signoff.jsonl` **不存在**。
- 任务队列 `pipeline/research-system/output/research_queue.json`：`total=146`、`combined_total=205`（146 初筛 + 59 P1）。
- 公司卡片 `data/company_cards.json`：`total=178`，`as_of="2026-12-25"`、`price_as_of="2026-12-25"`；`research_status` = 163 家「未研究」+ 15 家「已入总单」；德业股份 605117 带草稿 dossier。
- 测试基线（本次核对实跑）：
  - 公开仓 `python -m unittest discover -s tests -v`：**9 项 OK**（原 8 项 + 本次新增 `test_09_ai_handoff_contract`）。
  - 本地私有仓工作区 `research-system` 的 `pytest tests -q`：**105 passed**（注意：这套测试在私有/本地 `research-system`，不在公开仓）。
  - DSM 本地 clone `tests/test_fundamentals.py`：**69 项通过**；DSM `daily.yml` CI 回归测试步骤共跑 **11 个测试脚本**（原 10 个 + 本次新纳入的 `test_fundamentals.py`）。

## 4. 卡片数据覆盖（2026-12-27 快照，`risk_meta` / `fcf_meta`）
- FCF / 资产负债：`fcf_meta.coverage` = cashflow 178 / balance 178 / FCF 适用 168 / 金融 10；适用中非负 FCF>0 为 **152** 家、负 FCF **16** 家；净现金 >0 **124** 家；`debt_zero_assumed` **5** 家（300033 同花顺、002690 美亚光电、002884 凌霄泵业、603173 福斯达、688336 三生国健）。
- 利润表 / 股份支付 / 52 周（`risk_meta.coverage`）：
  - income **178**、EBIT/利息保障 **161**（金融 10 不适用；另 7 家非金融利息缺失或 ≤0：300033/002690/002884/688692/600066 缺失，601138/603092 为负）、减值 **178**。
  - SBC：`sbc_found=92` / `sbc_none=84`（年报披露不适用，记 0）/ `sbc_unparsed=1`（920982 锦波生物）/ `sbc_missing=1`（001232 嘉立创）。
  - 52 周回撤：当前 `drawdown52_cards=0`（线上 `metrics_2026-12-25.csv` 还没有 52 周三列，卡片提示「待 DSM 下一交易日更新」）。

## 5. 相关仓库与最新提交
| 仓库 | 可见性 | 远端 HEAD / 关键提交 | 说明 |
|---|---|---|---|
| `logic77lhl/china-quality-equity-research` | Public | 审计起点 `ec47e273`（CI daily delivery）；v2.6.3 业务提交 `7594a7f9` | tag `v2.1.1` = `f95f65a`（旧雷达审计基线） |
| `logic77lhl/daily-stock-metrics` | Public | `2e84283`（CI 纳入 test_fundamentals）；`baca1ff`（sbc.csv）、`6d4f372`（income+52周） | tag `pre-simplify` = `4858c323`；工作日北京 16:35 外部 cron dispatch 为主触发，3 档 schedule 兜底 |
| `logic77lhl/guanqi-research` | **Private** | 远端 `ff1afe6`（tag `v2.0.1-research-2026-12-24`） | **重要**：本地 `research-system/` 是它的 clone，但有 **158 行未提交/未跟踪变更**自 12-24 后一直没推私有仓（含 `research_kit/`、A–H 草稿、105 项 pytest 对应的新代码） |

## 6. 进行中任务登记（正在做但还没写完 handoff 的活；开工前先扫这里避免撞车）
> 格式：`开始时间 | ai_tool/model | device_label | 正在改的文件/范围`
- 暂无（2026-12-27 10:10 核对）。

## 7. 已知下一步事项（优先级从高到低）
1. **2026-12-28（周一，下一交易日）52 周回撤自动落地上线复核**（无需手动触发）：DSM 16:35 采集 → 写 `output/2026-12-28/DONE` → 自动 dispatch 观企 `daily-delivery.yml`（`as_of=2026-12-28`）→ `metrics_2026-12-28.csv` 含 `52周最高/52周最低/距52周高%` → 卡片 `drawdown52.available=true`、去掉「待更新」提示。预期 178 家均可算（预演中位回撤 -24.57%、回撤 >30% 为 72 家）。周二后做一次线上验收即可，完成后更新 `CURRENT_STATE.md`。
2. **本地私有仓 `research-system` 的 158 项变更是否同步到私有仓 `guanqi-research`**：需用户明确拍板（先做 token/敏感信息扫描，再按 `.gitignore` 排除 `raw/`、`output/`、PDF 提取件提交推送）。**换电脑用户在私有仓同步前，只能从原电脑拷贝本地目录才能拿到 12-25 之后的产线进展。**
3. **未启动的高股息 v1.3.0 候选方向**（需先出「仅测算不改规则」的差异清单给用户确认）：利息保障阈值、52 周深回撤价值陷阱、减值/归母偏高、SBC/归母偏高红旗；特别分红标记（`dividends.csv` 目前无特别分红标记字段）；行业中性化阈值。
