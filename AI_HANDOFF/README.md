# AI_HANDOFF — 多电脑 · 多手机 · 多 AI 协作与交接总目录

> **这个目录是干什么的**：记录「谁（哪个工具/模型，在哪台设备上）替这个项目做了什么、怎么做的、依据是什么、改到了哪个 commit、跑了哪些测试、还有什么没收尾」。让人和任何一个新接手的 AI，不用翻几小时的聊天记录，也能在 5 分钟内对齐现状。

## 两种阅读方式

1. **手机 / 电脑浏览器直接看（无需装环境）**：打开在线页面  
   https://logic77lhl.github.io/china-quality-equity-research/本期交付/AI协作与交接记录.html  
   （也可从首页顶部「延伸页面 → AI 协作与交接记录」点进去；页面由 `build_html.py` 自动生成，支持搜索。）
2. **在 GitHub 仓库里看（适合 AI 直接读文件）**：本目录全部为 Markdown / JSON 纯文本，路径全 ASCII，手机 GitHub 网页也不会出现中文路径转码问题。

## 文件导航（按阅读顺序）

| 顺序 | 文件 | 给谁看 / 什么时候看 |
|---|---|---|
| 1 | `CURRENT_STATE.md` | **每个 AI 开工前必读**：当前规则版本、冻结数字、最新 commit、测试基线、正在进行的任务与下一步 |
| 2 | `PROTOCOL.md` | **每个会动手改东西的 AI 必读**：红线、署名规范、写记录格式、提交与交接步骤、多机并发注意事项 |
| 3 | `REPO_MAP.md` | 搞不清「改哪个仓 / 改哪个文件 / 哪些文件是自动生成的不要手改」时看 |
| 4 | `HANDOFF_LOG.md` + `registry.json` | 查历史：某个功能是谁、什么时候、按什么思路做的（`registry.json` 是机器可读版） |
| 5 | `entries/*.md` | 单次任务的完整过程细节（含踩坑、试错、被否决的方案） |
| 参考 | `AUDIT_2026-12-27.md` | 2026-12-27 对三个相关仓库做的全量复核报告（含发现的问题与处理状态） |
| 参考 | `private_repo_manifest.json` + `update_private_manifest.py` | 私有仓 `guanqi-research` 的已跟踪文件目录清单（只有路径/大小/blob sha 与 commit/tag，**不含正文**），供无私有仓权限的外部 AI 查看结构与同步版本；同步私有仓后用脚本刷新 |
| 模板 | `TEMPLATE.md` | 写新记录时复制它，**禁止只写两三句流水账** |

## 给下一位 AI 的启动提示词（直接复制发给它）

> 你将接手 GitHub 仓库 `logic77lhl/china-quality-equity-research`（公开仓；姊妹采集仓 `logic77lhl/daily-stock-metrics`；私有研究仓 `logic77lhl/guanqi-research`）。
> 先完整阅读仓库内这 4 个文件再动手：`AI_HANDOFF/CURRENT_STATE.md`、`AI_HANDOFF/PROTOCOL.md`、`AI_HANDOFF/REPO_MAP.md`、`AI_HANDOFF/HANDOFF_LOG.md`（也可先查 `AI_HANDOFF/registry.json`）。
> 要求：
> 1) 严格遵守其中列出的冻结红线（证据台账 10 条 verified=0、不建签认台账、偏好分权重 40/25/15/10/10 且 J 不进分、不输出买卖建议/目标价、高股息改规则须升版本出差异清单）。
> 2) 不得把私有仓/本地草稿/PDF 原文或任何 token 密钥推到公开仓；推送前先拉取远端（CI 会自动提交 `daily delivery`）。
> 3) 完成实质改动后，按 `AI_HANDOFF/TEMPLATE.md` 在 `AI_HANDOFF/entries/` 写一篇记录（如实署名你的工具名与模型名、设备标签，未验证的事标 unknown/未验证），登记 `registry.json` 与 `HANDOFF_LOG.md`，更新 `CURRENT_STATE.md`，运行 `python AI_HANDOFF/build_html.py` 更新手机阅读页，再跑 `python -m unittest discover -s tests -v`（必须全过）。
> 4) 最终答复里给出：改了哪些文件、测试结果、commit SHA、线上验收结果、未完成的遗留项。

## 维护规则（一句话版）

- 写记录三件套（缺一不可）：`entries/<新文件>.md` + `HANDOFF_LOG.md` 加一行 + `registry.json` 加一条；有状态变化再同步 `CURRENT_STATE.md`。
- 写完跑一次：`python AI_HANDOFF/build_html.py && python -m unittest discover -s tests -v`（CI 的 `test_09_ai_handoff_contract` 也会检查你有没有漏登记或把链接写断）。
- 历史条目如果归属信息不全，**标 `unknown` / 「未署名」**，不要事后补一个猜的模型名。本目录里 2026-12-27 之前的历史条目是根据 git 提交、CHANGELOG、本地工作日志（`.workbuddy/memory/`）回填的，已在每篇注明证据来源。
