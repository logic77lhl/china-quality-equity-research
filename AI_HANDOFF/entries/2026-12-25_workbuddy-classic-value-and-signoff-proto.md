# 纳入《聪明的投资者》《证券分析》视角、经典检查项与人工复核交互原型

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261225-classic-and-review` |
| 起止时间 | 2026-12-25（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | 未逐笔记录 / unknown |
| 设备标签 / 环境 | 原工作机 PC-Windows |
| 证据依据 | 本机 `.workbuddy/memory/2026-12-25.md`、`research-system/docs/观企-经典价值投资看公司角度与指标映射表-2026-12-25.md`、`research-system/docs/人工复核交互调研与轻量设计-2026-12-25.md`、`research-system/scripts/classic_checks.json`、`build_classic_checks.py`、`build_signoff_prototype.py` |
| 涉及仓库 | 本地私有仓工作区 `research-system/`（远端私有仓此日未推送新 commit） |
| 任务状态 | 已完成本地产出（未推送私有远端） |

## 1. 用户原始意图与指令要点
- 把格雷厄姆《聪明的投资者》《证券分析》的研究视角纳入企业卡片与复核问题，而不是另造一套打分阈值；
- 人工复核流程要有轻量可用的交互思路，但在正式签认机制未经确认前**不能污染正式证据台账**（保持人工签认 0）。

## 2. 怎么做的（可追溯产物）
- 经典书籍视角映射：产出 `research-system/docs/观企-经典价值投资看公司角度与指标映射表-2026-12-25.md`，把书中安全边际、盈利质量、财务稳健、长期记录、管理层与股东回报等视角映射到现有 A–H 维度和问句。
- 脚本化与规则固化：`scripts/classic_checks.json` 与 `scripts/build_classic_checks.py`，书中阈值/经验数字只转写为**研究问句与反方检验条件**，不作为买卖信号、不进偏好分。
- 人工复核交互：`scripts/build_signoff_prototype.py` 生成原型 `docs/人工复核交互原型-300573.html`（以汉钟精机 300573 为样例），配套调研设计文档《人工复核交互调研与轻量设计-2026-12-25.md》。正式落点设计上与 `evidence_signoff.jsonl` 隔离——当前冻结约束仍是**不创建正式签认文件**。
- 同期延续价格层定期复核与 146 家研究队列初筛说明（`docs/146家研究队列-初筛任务卡说明-2026-12-24.md`、`scripts/periodic_review.py` 等）。

## 3. 改了哪些文件
- 见上文 `research-system/docs/`、`scripts/`、`scripts/research_kit/`（12-25 日志另记录 `api_extras.py` 等接口优先原则在 12-26 全面落地）。注意：这些文件属于**私有仓/本地 `research-system`**，当前公开仓 `pipeline/research-system/` 只带了一个精简子集。

## 4. 红线核对
- `data/evidence.jsonl` 保持 10 条、`verified=0`，未建 `evidence_signoff.jsonl`；书中经验阈值未被做成自动买卖指令。

## 5. 换电脑提醒
- 想看完整 `classic_checks.json`、映射表或复核原型，必须在原电脑 `research-system/` 或（私有仓同步后）克隆 `guanqi-research`，公开仓没有这个完整子目录。
