# research-system V2 终端 + A–H 深研产线（含一次有记录的另一 AI 并行工作）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261224-v2-terminal-pipeline` |
| 起止时间 | 2026-12-24（北京时间，跨日间至 18:07 及晚间） |
| AI 工具 / 客户端（`ai_tool`） | 主体：WorkBuddy；其中 P1 第 3 家盛弘股份与 `research_kit/` 初建：**「另一 AI」（本机日志原话，工具/模型未署名）** |
| 模型（`model`） | WorkBuddy 当时模型未逐笔记录；另一 AI 的模型 unknown |
| 设备标签 / 环境 | 原工作机 PC-Windows（同一本地工作区 `research-system/`） |
| 证据依据 | 本机 `.workbuddy/memory/2026-12-24.md`（18:07 进度盘点明确记载「另一 AI 完成…」）、`research-system/docs/` 多份验收报告、`guanqi-research` commit `6905b03`/`ff1afe6` |
| 涉及仓库 | 本地 `research-system/`（远端私有仓 `logic77lhl/guanqi-research`）；当时公开仓 `f95f65a` 与 DSM `80f9651` 保持只读未动 |

## 1. 用户原始意图与指令要点
- 把仪表盘升级为「观企 · 长期企业研究执行工作台」（研究终端 V2），跑通单公司 A–H 八维深研 → 草稿证据台账 → 机械核验产线；保护正式证据台账不被草稿污染。
- 过程中存在**多个 AI 会话在同一台机器同一目录并行工作**的情况。

## 2. 怎么做的
### A. WorkBuddy 侧：V2 终端、V2.0.1 品牌与移动端
- 新增/改造 `src/research.py`（A–H 八维档案 + 覆盖 + 口径核查 + 年度序列）、`src/report_pages.py`（日报/周报/月报结构化）、`src/terminal.py`（CSS/JS 模板与 SVG 图表），单文件离线 HTML `output/dashboard.html`（约 2.33MB）。
- 口径快照：提醒 96 条 / 去重 67 家；风险三族 54 条 / 47 家（盈利恶化 36、预期下修 24、估值过热 17、流动性 1）；标签词表 14 类出现 12 类；覆盖 147 主体（立项 1、未研究 146、verified 0、正式台账 10）。
- 修移动端 390/768 宽度横向溢出：`grid-template-columns:minmax(0,1fr)` 与 `.shell>*{min-width:0}`；主看板与「观企-研究队列工作台」互加入口链接；拍 1440/768/390 三档截图验收。
- 测试从 16 项扩到 **31 项 OK**、一致性核对 42/42、node --check 通过。
- 推私有仓：`guanqi-research` 首次提交 `6905b03`（44 文件）→ 验收报告提交 `ff1afe6`（tag `v2.0.1-research-2026-12-24`）；提交前做 token 正则扫描（`gho_`/`ghp_`/`github_pat_` 0 命中）；`.gitignore` 排除 `raw/` 原始 PDF、全文提取、`output/`、截图、缓存。此后再没推送过私有仓（见 `CURRENT_STATE.md`）。

### B. 另一 AI 侧（据 WorkBuddy 18:07 盘点日志，非本助手亲眼逐行记录）
- 完成 P1 第 3 家 **盛弘股份 `300693`（`A300693`）** 研究档案与 **25 条草稿台账**（18 事实 / 5 推断 / 2 预测）+ 90 个派生指标；机械核验 **18/18 confirmed**，3 处页码回写，草稿 `verified` 仍 0。
- 建成可复用产线 `scripts/research_kit/`（模块含 init/db/fetch/scan/check/merge 与 `db_lookup.py` 等）。最后写入时间 15:54，之后约 2h13m 无新落盘，WorkBuddy 于 18:07 盘点接手同步前端（DONE 同步为 3 家：德业 605117、宁德 300750、盛弘 300693，工作台重生成 675,602 bytes，正式台账仍 10 条、HEAD `ff1afe6` 未动）。

### C. 后续批量产线（12-24 至 12-25 延续）
- 新建 `scripts/batch_p1_draft.py` 等，对 A 股全队列 **104 家** 跑「机械采集 → A–H 草稿 → 草稿台账 → 独立机械审计」。
- 关键工程修复：
  1. 年报 PDF 页码索引 `page_index` 必须先判「**半年度报告**」再判「年度报告」（前者包含后者子串，否则半年报覆盖年报）；
  2. `dsm_cache` 各键结构为 `{locator, row_count, sample}`，实际指标在 `sample` 子字典，不能整 dict 直接读数；
  3. 事实/推断/预测三类条目分开计数，草稿台账与正式 `evidence.jsonl`（10 条）物理隔离。

## 3. 涉及文件/目录（多在本地私有仓工作区，不在公开仓）
- `research-system/src/`（`research.py`、`terminal.py`、`report_pages.py` 等 15 个模块）、`scripts/research_kit/`、`scripts/batch_p1_draft.py`、`scripts/audit_draft_batch.py`、`scripts/build_queue_workbench.py` 等；`research/605117-德业股份/`、`research/300693-盛弘股份/` 等公司目录；`research-system/docs/` 下《V2终端整改验收报告-2026-12-24.md》《私有仓库安全检查与工作台验收报告-2026-12-24.md》《研究队列最终核查报告-2026-12-24.md》等。

## 4. 红线核对
- 全程正式 `evidence.jsonl` 10 条、`verified=0`，未创建正式签认台账；研究草稿全部标 `verified=0` 与草稿属性。

## 5. 给后来者的启示
- **「另一 AI」的工具名与模型从未被记录**，这正是用户这次要求建 `AI_HANDOFF` 的直接痛点。以后任何 AI 接手别人的半成品（如当天 WorkBuddy 接另一 AI 的 `research_kit`），都应在本目录写明「我接的是谁的产物、证据是什么」。
