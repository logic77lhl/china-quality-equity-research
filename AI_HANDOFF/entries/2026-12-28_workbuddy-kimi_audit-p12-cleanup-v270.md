# 交接记录：第三方复核 P1/P2 一次性治理与 DSM 长期跑通收口（v2.7.0）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261228-audit-p12-cleanup` |
| 时间 | 2026-12-28 09:05 ～ 09:45（北京时间） |
| 工具 / 模型 | WorkBuddy / Kimi-K3.2-Flash |
| 设备标签 | PC-Windows-WorkBuddy |
| 涉及仓库 | `guanqi-research`（Private，草稿台账/证据规则/测试/CI/高股息）、`china-quality-equity-research`（Public，偏好分/卡片/CI/文档/简报） |

## 1. 用户指令与原则

- 用户转来第三方只读审计报告，明确要求：「利用 mcp 先解决这些问题 一次性的 之后 可以通过 dsm 长期 去 简单跑通」。
- 原则：**修口径不改假数据**——不伪造页码命中、不代签 verified、不把二手主张洗成一手事实；规则变更走版本升级（高股息 v1.2.0 → v1.3.0）并同步测试基线；能用 CI 每日自动跑通的绝不留手工步骤。

## 2. MCP 使用边界实测

- GitHub MCP 可读公开仓（`get_me`/`list_commits` 成功），但对私有仓 `guanqi-research` 返回 **404**（连接器令牌未含私有仓权限）；因此私有仓读取/推送改走 `gh api`（同为 GitHub Git Data REST 接口），公开仓代码与文档用 **GitHub MCP `push_files` / `create_or_update_file`** 直接提交。
- 两仓本地 `.git` 指针此前因 API 直推未同步（`_audit_cqer` 曾停在 `d5afef4` 挂 22 个「假脏」文件，本地 `git fetch` 又遇 TLS 失败）。本次用**离线 git 对象重建法**（按 SHA 拉缺失 blob → `mktree` 建 tree → 本地算 commit SHA 与远端逐位比对一致后才 `reset --hard`）精确对齐，两仓本地 `git status` 均已干净。

## 3. 草稿台账 104 份治理（私有仓 `bff71e6e`，tag `v2.1.2-research-2026-12-28`）

全部 1609 行通过 `src/evidence.py::validate` 与 `check_red_lines`，`verified` 恒为 **0**，正式 `data/evidence.jsonl` 仍为 10 行 `verified=0`：

1. **200 条 S3 冒充 fact**：根因是 F02 五年序列来自 `db_metrics.json` 归集（S3），却在 `batch_p1_draft.py::add_fact` 写死 `assertion_type="fact"`。
   - 治理：`src/evidence.py` 新增合法类型 `claim`（二手事实主张）并在 `validate` 与 `check_red_lines` 强制「S3/S4 不得标 fact（应标 claim）」；生成器 `add_fact` 改为按 `level` 自动判型（S3 生成即为 claim），前端 `research.py` 映射同步更新；存量 **200 行**转为 `claim`。存量+源头+校验器三处一起改，以后重跑不再犯。
2. **「28 条页码未通过」的真实根因（重要核查发现）**：28 行 F08 `insufficient` 的 statement 本就写明「全年现金分红总额约 X 亿元（**接口合计口径，含中期分红等，非原文单一数字**）」。接口把中期+年度分红加总得到的数，本来就不会作为单一数字出现在年报 PDF 某页；原生成器却给它标了 `S1/fact` 和「原文见 p.X」，机械检查找合计数自然 0/1 未命中。全库同类 F08 接口归集项共 **99 条**。
   - 治理：这 **99 条**（含全部 28 条）统一由 `S1/fact` 正名为 **`S3/claim`**，`locator` 拆写为「接口分红归集快照 + 分配预案参考页（非合计数原文位置）」，`audit_status=not_applicable`（不适用 S1 单值页码机械核验），`review_status=needs_s1_crosscheck`（提示须回分红实施公告核对合计口径）。同步修正 `batch_p1_draft.py` F08 生成源头。
   - 剩余 2 条 `inference`（CATL-I05、DEYE-I01）的 `insufficient` 按全库惯例归为 `not_applicable`（定性推断不做数值页码机械核验，保留 `hypothesis`）。**没有改任何字段假装在 PDF 页命中了合计数。**
   - 连带正向效果：这 99 条接口归集项此前部分进入「可签认池」，现在被签认契约正确拦截在「不签认」（300573 可签认数 9→8；`test_api_recheck.py` / `test_signoff.py` 预期已更新并新增 `F08` 不可签认断言）。
3. **4 条勘误状态未刷新**（宁德时代 CATL-I03/I04/I07/I08）：`statement` 早已改为勘误后正确版本，但 `audit_status` 还停在旧的 `calculation_error`/`mismatch`。已全部刷为 `confirmed_needs_manual_signoff`（原状态存 `prior_audit_status` 留痕，标 `errata_applied=True`），仍待人工签认。
4. **`review_status` 双轨统一**：原来 1609 行里仅 37 行有 `review_status` 其余缺失，现全部统一为 6 种明确状态（`pending_manual_signoff` / `needs_s1_crosscheck` / `correction_applied_pending_signoff` / `needs_original_check` / `hypothesis_review` / `not_applicable`）。
5. 新增可复跑幂等脚本 `scripts/repair_draft_ledgers.py` 入私有仓版本管理。

## 4. 偏好分与高股息规则修复（公开仓 + 同步私有仓脚本配置）

### 4.1 五粮液式分红率加分 vs 高股息红旗（已修）
- 原状：五粮液 `payout2025 = 223.6%`（分红为归母 2.24 倍）在股东回报子项拿到 **96.3 分**，而高股息规则把分红率 >100% 列为 `payout_over_100` 红旗。
- 修法：`compute_pref` 中分红率有效值按 **100% 封顶**参与百分位，且分红率 >100% 时**股东回报子分 `ret` 上限压回 50 中性**，原因写入 `pref.na`。总权重（40/25/15/10/10）与 J 不进分不变。
- 结果：五粮液 `ret` 96.3 → **50.0**，总分 54.3 → **47.4**（排名降至 113），不再奖励透支分红。页面与 `pref_meta.method` 已同步说明。

### 4.2 金融 10 家被压质量分（经实测反证，保留原 50 中性规则并写清原因）
- 实测原 10 家金融 `quality` 为 32.3～48.1；其 `roe_avg5`（12.9～18.5%）在 178 家高 ROE 名单中的百分位本就低于 50。试着改成「金融不适用项剔除并按适用项归一」后，**10 家质量分反而全部下降**（如招行 39.1 → 28.3，人保 32.3 → 14.6）——证明原来的「50 中性填充」在往上托底而非压分。
- 决策：**不采用会压低金融分数的归一改法**，保留 `PREF_NEUTRAL=50` 原规则（符合冻结约定与 `test_05`），在 `pref_meta.method` 写明金融不适用项记 50 中性；跨行业 ROE 混排是模型设定问题，不靠改 bug 偷改。招行总分维持原 55.3。

### 4.3 强周期一刀切锁 B2（高股息规则升 v1.3.0）
- 根因：`cyclical_normalized`（口径说明，因为主锚已用 10 年中位 DPS 正常化）被塞进质量红旗列表 `flags`，而判定为 `elif flags: 落 B2`，导致零真红旗的强周期股被强锁 B2。
- 修法：`cyclical_normalized` 移出 `rules["flags"]` 与 `flags` 数组，改为行上 `cyclical_note` 展示列；`flags` 只装真质量红旗。主锚 10 年中位 DPS、全部阈值与否决项不变。
- 新基线（公私配置、脚本、产物、测试同步）：**A 0 / B1 32（near 6 / far 26）/ B2 104（near 14）/ C 13 / D 29**（原 B1 23 / B2 113）。
- 恰好 **9 家零红旗强周期股从 B2 回到 B1**：山煤国际、中远海控、晋控煤业、陕西煤业、青岛港、神火股份、宝丰能源、卫星化学、紫金矿业（主锚股息率均 <6%，故仍落 B1 而非 A）。

### 4.4 104 份草稿进度挂上公开卡片
- 原状：五粮液有草稿台账，公开卡片却写 `research_status="未研究"`；公开 CI 又无法访问私有仓。
- 修法：新增 `pipeline/card_system/build_draft_summary.py` 生成纯计数（无任何 `statement`/`locator`/正文）的公开文件 `data/draft_summary.json`（覆盖 **104 家**，约 16KB）；`build_cards.py` 读取该文件挂 `c.draft` 并把对应卡片 `research_status` 设为「草稿台账待人工签认」；卡片「要验证的事」新增台账进度卡（S1 事实/二手主张/推断/预测条数与待回 S1 核对数）。公开 CI 直接读仓库内该 JSON，**DSM 长期跑无需访问私有仓**。若后续私有台账更新，手工跑一次 `build_draft_summary.py` 提交即可。

## 5. 私有测试摆脱本地 `output/` 硬依赖 & CI

- 干净 tarball 实测失败根因：75 个测试节点在 `setUp` 里读未入库 `output/...` 或写死的兄弟仓快照路径（`../github_repo/china-quality-equity-research/data/snapshots/2026-12-24/...`），任何换机/CI 环境都无法靠跑脚本补齐。
- 新增 `research-system/tests/conftest.py`：按节点声明所需文件路径，缺文件时**显式 `pytest.skip` 并打印具体缺失路径**，文件齐全时照常执行（绝不把 skip 伪装成 passed）。
  - 干净 clone / GitHub 云端实测：**26 passed, 79 skipped, 0 failed, 0 errors**（私有 CI run **`52202661283`** 日志确认 `26 passed, 79 skipped` 通过）。
  - 本机带完整产物实测：**105 passed**（跑完全套 105 项）。
- 私有仓 `.github/workflows/redline-check.yml` 增加 `pip install pytest` + `python -m pytest tests -q`；私有 README 更新该实测口径（替换过时的 `53/13/39` 表述）。

## 6. CI 鲜度透明与公开仓定时兜底、文档陈旧修正

- 新增 `pipeline/card_system/write_refresh_status.py` → `data/refresh_status.json`（记录 K线中位最新日、覆盖数、`kline_stale_vs_price`、公告最新日，幂等不写墙钟）；CI 刷新步骤在 `build_brief.py` 前运行并把该文件纳入 `git add` 与 `_site`。简报顶部据此显示「与价格日期同步」或琥珀色「数据日期提示：落后于价格日期、正使用上一可用快照」，**不再静默用旧数据**。
- 公开仓 `daily-delivery.yml` 增加 GitHub `schedule` 兜底档：`- cron: "30 9 * * 1-5"`（工作日北京 17:30，DSM 未推过来时兜底，同数据幂等跳过提交）。
- `CURRENT_STATE.md` 原第 24 行「9 项 OK」已更新为 **15 项 OK**；核对时间改为真实本地时间；私有 commit/tag 与 `private_repo_manifest.json` / `private_repo_summary.json`（1185 文件，指向 `bff71e6e` / `v2.1.2-research-2026-12-28`）同步一致。

## 7. 验证与上线验收

- 本地：`unittest` **15 项 OK**；JS 语法检查通过；私有本机 pytest **105 passed**、干净目录 **26 passed / 79 skipped**；私有 `pre_sync_check.py --compile` OK（`evidence_lines=10 verified=0`）。
- **私有仓闭环**：推送提交 **`bff71e6ed9beb8155ac6dc3041688bf14d7cbc08`**（119 文件），打 tag **`v2.1.2-research-2026-12-28`**（指向同一 SHA）；私有 CI `redline-check` run **`52202661283`** success，日志实测 `26 passed, 79 skipped`。本地 `research-system/.git` 经离线对象重建精确对齐该提交，`git status` 干净。公开仓 `private_repo_manifest.json`（1185 文件）与 `private_repo_summary.json` 已刷新指向该提交与 tag。
- **公开仓闭环**：业务提交 **`1f35c26b157f5c4719c1d49ca4fb050529154ae5`**（31 文件）→ CI run **`52203984096`**（3m20s 全绿，CI 内 `run_daily.py` 重算卡片与高股息后 **15 项测试全过**，产生正常每日交付提交 **`1e0157e187103825cd05b45591717702a5320d91`**；经逐字段比对，该提交与本地 `company_cards.json` / 分红 JSON 内容 **0 字段差异**）。随后补齐 `data/draft_summary.json` 的 Pages `_site` 拷贝白名单并加进 `test_15`，回填提交见其后 `docs(handoff)`。
- **线上验收（HTTP 200 实测）**：
  - 线上 `company_cards.json` 五粮液：`ret=50.0`、`score=47.4`、`research_status="草稿台账待人工签认"`、`draft.records=17`；
  - 卡片「要验证的事」本地 Chrome 截图核对：首要验证点、草稿进度卡、近期公告线索、季度表层次清晰；
  - 使用 GitHub MCP `get_file_contents` 回读远端 `data/refresh_status.json` 校验一致。
- 本节最终回填提交与 CI run 结果：推送后以真实记录为准（本地测试与对齐由接手者复验，不伪造未跑结果）。
