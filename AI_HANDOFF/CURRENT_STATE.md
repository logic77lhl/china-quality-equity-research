# CURRENT_STATE — 当前真实状态快照（新 AI 开工第一份必读）

> 最后核对时间：**2027-01-02 21:15（北京时间）**，核对基准：公开仓 `v2.9.0`（v2.9.0 把全市场初筛做成 `pipeline/screening/` 可复现年度模块——rules.json 口径 + data/ 紧凑快照 + screen.py 确定性重算 + fetch.py 抓取 + run.py 年度判断；页面新增 ⓪ 六条结论、出榜归因、在榜年数分布；复核修正 A 股金融股息率未并中期 → A 股 71→77、去重 143→149；滚动 22 榜 243 家 / 留存 34% / 连续 16 年不变；接入 daily-delivery 与新增 screening-refresh.yml）。
> **注意时效**：本文件描述的是写入时刻的状态。如果你看到的日期已晚于 2026-12-28，52 周回撤覆盖数等每日指标请以 `data/company_cards.json` 实测和 `registry.json` 最新条目为准，并顺手更新本节。

## 1. 一句话现状
公开仓已是「观企 · 公司卡片目录」工作台（当前版本 **v2.7.0**，上一业务版本 v2.6.3 引入 income/SBC/52周派生，v2.6.4 建 AI_HANDOFF 交接体系，v2.6.5 补私有仓同步说明，v2.6.6 审计加固，v2.6.7 页面减负，v2.6.8 接入主营构成，v2.6.9 一页基本判断，v2.6.10 独立技术面日 K）：178 家卡片 + 观企偏好分 + FCF/资产负债 + 利息保障/减值/SBC/52周回撤派生 + 高股息 A/B1/B2/C/D 介入复核（规则 v1.2.0），数据由 DSM 每交易日 16:35 采集后自动推送构建并部署 GitHub Pages。**私有研究仓 `guanqi-research` 已于 2026-12-27 完成补同步并加固**（远端 commit `bff71e6`，tag `v2.1.2-research-2026-12-28`），两仓分工与哪些内容不进 GitHub 见公开仓 `README.md`「## 0.」节与 `REPO_MAP.md`。老的 v2.1.1 估值雷达仓库结构保留在 tag `v2.1.1`（`f95f65a`）。

## 2. 版本与规则一览（改规则必须同步这里与测试）

| 项目 | 当前版本 / 配置 | 关键口径与基线数字 | 校验位置 |
|---|---|---|---|
| 观企仓库版本（CHANGELOG） | **v2.12.0**（初筛页文字层只留数字与口径；v2.11.0 港股龙头与中概股核对（港股龙头与中概股手工核对表 + 财年错位 / ADR 币种披露；v2.10.0 护城河核查；v2.9.1 审计补披露；v2.9.0 初筛模块化）（2027-01-02，全市场初筛做成 `pipeline/screening/` 可复现年度模块 + 结论区；v2.8.2 滚动五年窗口；v2.8.1 重做名单+评分；v2.8.0 新增该页） | v2.6.4 建交接体系；v2.6.5 私有仓补同步；v2.6.6 审计加固；v2.6.7 页面减负；v2.6.8 接入 178 家 2025 年报主营构成；v2.6.9 「一眼看懂」改五句基本判断；v2.6.10 新增独立「技术面」日 K 标签页（只增呈现，不进偏好分）；业务最新 v2.6.3 | `CHANGELOG.md` |
| 观企偏好分 | 质量 40 / 估值 25 / 股东回报 15 / 成长 10 / 季报健康 10（%） | 178 家内百分位加权，缺失 50 中性，**J 不进分** | `pref_meta` / `test_05` |
| 价格层规则 `market_review_rules.json` | **v2.0.0** | KDJ(9,3,3)、`min_bars=120`；日 J<20 超卖 / J<0 共振新低 / J>80 超买；无月线周线红黄绿 | `test_01` / `test_02` |
| 季报三色规则 `review_rules.json` | **v1.0.0**（本次已补入公开仓 `pipeline/research-system/config/`） | 红：ST/累计归母≤-30%/单季亏损/单季同比≤-50%；黄：累计归母≤-10% 等 8 项 | `output/periodic_review/季报复核-2026Q3.json` |
| 高股息规则 `dividend_review_rules.json` | **v1.3.0** | **A 0 / B1 32（near 6 / far 26）/ B2 104（near 14）/ C 13 / D 29**（v1.3.0 解锁 9 家纯周期误锁 B2；阈值/否决未变）；`ocf_basis={"actual":168}`；`implied_below_req=82`；V1=2（688213、301200） | `test_06` / `dividend_review.py` |

## 3. 冻结红线实测（2026-12-27 在干净克隆上核对）
- 证据台账 `pipeline/research-system/data/evidence.jsonl`：**10 行，verified 全为 0**；`evidence_signoff.jsonl` **不存在**。
- 任务队列 `pipeline/research-system/output/research_queue.json`：`total=146`、`combined_total=205`（146 初筛 + 59 P1）。
- 公司卡片 `data/company_cards.json`：`total=178`，`as_of="2026-12-25"`、`price_as_of="2026-12-25"`；`research_status` = 163 家「未研究」+ 15 家「已入总单」；德业股份 605117 带草稿 dossier。
- 测试基线（本次核对实跑）：
  - 公开仓 `python -m unittest discover -s tests -v`：**23 项 OK**（15 项 + `test_screening.py` 8 项，含 v2.10.0 moat 覆盖校验：计数自洽 / 评分有界 / 窗口连续 / 历史行过门槛 / 归因事件数 / A 股无重复与 ST / 页面已渲染）。
  - 本地私有仓工作区 `research-system` 的 `pytest tests -q`：**105 passed**（本机有 `output/` 产物）；**干净 clone（无 `output/`）实测 53 passed / 13 failed / 39 errors**，失败/报错均为缺本地 `output/`，换机要跑全套需拷贝或重建 `output/`（私有仓 README 已写明）。私有仓静态检查 `python scripts/pre_sync_check.py --compile`：**OK**（干净 clone 可跑，私有仓 CI `redline-check.yml` 自动执行）。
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
| `logic77lhl/china-quality-equity-research` | Public | v2.6.5 文档 `1b5ba12`→`a4f308e`→CI `610a017`（run 52044686009）；**v2.6.6 加固 `8f3633d8`→CI `22d73ec6`（run 52061165214 成功）**；后续登记提交见 `git log -1` | tag `v2.1.1` = `f95f65a`（旧雷达审计基线） |
| `logic77lhl/daily-stock-metrics` | Public | `2e84283`（CI 纳入 test_fundamentals）；`baca1ff`（sbc.csv）、`6d4f372`（income+52周） | tag `pre-simplify` = `4858c323`；工作日北京 16:35 外部 cron dispatch 为主触发，3 档 schedule 兜底 |
| `logic77lhl/guanqi-research` | **Private** | 远端 **`bff71e6ed9beb8155ac6dc3041688bf14d7cbc08`**（tag **`v2.1.2-research-2026-12-28`**；首次补同步 `5911b60` / tag `v2.1.0-research-2026-12-27`） | **已同步并治理台账/测试/高股息规则**：本地 `research-system/` 含 **1,183** 个跟踪文件、0 未提交积压；新增 `requirements.txt`、`scripts/pre_sync_check.py`、`.github/workflows/redline-check.yml`。`raw/` PDF、`output/` 等仍只在本地不入 GitHub。无私有权限设备先看 `private_repo_summary.json`（约 2–3KB 摘要）再看 `private_repo_manifest.json`（1,183 条路径，不含正文） |

## 6. 进行中任务登记（正在做但还没写完 handoff 的活；开工前先扫这里避免撞车）
> 格式：`开始时间 | ai_tool/model | device_label | 正在改的文件/范围`
- 暂无（2026-12-27 10:10 核对）。

## 7. 已知下一步事项（优先级从高到低）
1. **2026-12-28（周一，下一交易日）52 周回撤自动落地上线复核**（无需手动触发）：DSM 16:35 采集 → 写 `output/2026-12-28/DONE` → 自动 dispatch 观企 `daily-delivery.yml`（`as_of=2026-12-28`）→ `metrics_2026-12-28.csv` 含 `52周最高/52周最低/距52周高%` → 卡片 `drawdown52.available=true`、去掉「待更新」提示。预期 178 家均可算（预演中位回撤 -24.57%、回撤 >30% 为 72 家）。周二后做一次线上验收即可，完成后更新 `CURRENT_STATE.md`。
2. **私有仓后续同步纪律（本次历史欠账已补齐，以后别攒着）**：以后在私有仓 `guanqi-research`（本地 `research-system/`）做的实质改动，完成并测试后应推私有远端并打新 tag；写公开仓 `AI_HANDOFF/` 条目时只写摘要与私有 commit SHA（不要贴私有正文），并跑 `python AI_HANDOFF/update_private_manifest.py --repo-dir <本地 research-system 路径> --tag <已推送且指向 HEAD 的 tag>` 刷新 `private_repo_manifest.json`（约 183KB）与 `private_repo_summary.json`（约 2–3KB，给外部 AI 先读）；脚本会校验 origin、干净工作区、远端 main/tag 与 HEAD 一致、GitHub 实时可见性为 private。注意：**原始 PDF / `raw/` / `output/` 永远不进 GitHub**；干净 clone 无 `output/` 时全套 pytest 只有 53 passed / 13 failed / 39 errors（需拷贝或重建 `output/`，见私有仓 README）；没有私有仓权限的外部 AI（如未授权网页版 ChatGPT）只能看公开仓摘要与 manifest，不要对它谎称读到了私有文件正文。
3. **未启动的高股息 v1.3.0 候选方向**（需先出「仅测算不改规则」的差异清单给用户确认）：利息保障阈值、52 周深回撤价值陷阱、减值/归母偏高、SBC/归母偏高红旗；特别分红标记（`dividends.csv` 目前无特别分红标记字段）；行业中性化阈值。
