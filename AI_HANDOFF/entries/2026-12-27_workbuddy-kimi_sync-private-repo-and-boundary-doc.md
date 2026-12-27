# 私有研究仓补同步至 GitHub 私有远端 + 在公开仓写清两仓分工与边界（v2.6.5）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261227-private-sync-boundary` |
| 起止时间 | 2026-12-27 09:50 ～ 10:35（北京时间；公开提交时间 10:28/10:30 属实） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | Kimi-K3.2-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | 原工作机 `PC-Windows-WorkBuddy` / Windows + Python venv + git + gh CLI |
| 证据依据 | 本次会话亲自执行（git status -uall 展开 1,138 文件、密钥扫描、pytest、git push 与 gh api 远端核验） |
| 涉及仓库 | `logic77lhl/guanqi-research`（Private，本次推送）、`logic77lhl/china-quality-equity-research`（Public，写说明与清单） |
| 任务状态 | 已完成并上线（私有仓已推验证；公开仓 `1b5ba12`→`a4f308e`→CI `610a017`，Actions run `52044686009` 成功） |
| 关联前序记录 | `20261227-ai-handoff-audit` |

## 1. 用户原始指令
- 原话：「也要同步的 而且 要在公开仓库说明白的」。
- 含义两层：① 把前一份审计报告 P5 指出的「本地私有研究仓自 12-24 起积压未推」同步到私有 GitHub 仓；② 在**公开仓**清楚说明私有仓同步了什么、两仓分工、哪些内容依旧不进 GitHub、换电脑和无权限 AI 分别怎么办。

## 2. 动手前的安全核查（私有仓 `research-system/`）
- 远端 `git ls-remote` 确认私有仓 `main` 为 `ff1afe650805...`，与本地 HEAD 完全一致（无远端新提交冲突）；`gh repo view` 复核 `visibility=PRIVATE`。
- `.gitignore` 已覆盖 `__pycache__/`、`output/`、`_*`、`.venv/`、`docs/screenshots/`、`research/**/raw/`、`research/**/audit/text/`、`*.pdf`、`.env*`、`*.key`、`*.pem`。
- 将 158 行折叠 status 展开（`-uall`）后得到 **1,138 个文件**（3 个修改 + 1,135 个未跟踪文件），合计仅 **10.8 MB**，全部是 `.json` / `.md` / `.jsonl` / `.py` / `.txt` / `.html` / `.csv`，**0 个 PDF、0 个超过 2MB 的大文件**（最大为 762KB 的 `research/300750-宁德时代/audit/snapshot_compact.json`；17 个 `.txt` 均为 3–32KB 的审计 grep/片段摘录，不是 PDF 全文）。
- 密钥扫描：强特征正则（`ghp_`/`github_pat_`/`AKIA`/私钥块/`sk-`/Slack token）**0 命中**；通用 `key/token/secret/password = "..."` 赋值扫描也 **0 命中**。
- 台账与测试：正式 `data/evidence.jsonl` 仍 **10 行**、与 HEAD diff 为空（未改）；同步前 `pytest tests -q` 实跑 **105 passed**（22.85s）。

## 3. 私有仓怎么提交的（改了哪些内容）
- 先给私有仓 `README.md` 新增「**2026-12-27 多设备全量同步说明（重要）**」小节（写在 `## 0.` 前），写明本次入库范围、不入 GitHub 的本地排除内容，以及换电脑的三个环境注意点：
  - `config.json` 默认 `workspace: ".."` 且 `radar_repo`/`dsm_repo` 指向同级 `github_repo/china-quality-equity-research`（需 tag `v2.1.1` 才有 `data/snapshots/2026-12-24/`）和 `github_repo/daily-stock-metrics`；
  - `research_kit` 默认 venv python 路径为 Windows 写法 `../.venv/Scripts/python.exe`，Mac/Linux 要改；
  - AI 交接记录统一写到公开仓 `AI_HANDOFF/`，私有正文不要写进公开仓。
- `git add -A` 后核验暂存 **1,138** 个文件，反向 grep `.pdf`、`/raw/`、`/audit/text/`、`output/`、`__pycache__`、`.env` 结果为 **NONE_FORBIDDEN**。
- 提交（author Hailong，沿用仓库 git 配置）：message `feat(sync): 同步 12-25~12-27 本地研究产线（research_kit/定期复核/高股息/104 家 A-H 草稿与测试，105 passed）`。
- 打标签 `v2.1.0-research-2026-12-27` 并 push `main` 与该 tag 成功：`ff1afe6..5911b60`；完整 commit SHA **`5911b600f2f99d2aef08b39cd5f00d4116a3c156`**。
- 推送后远端复核：`visibility=private`、`pushed_at=2026-12-27T02:25:58Z`、本地 `git status --short` = **0 行（干净）**、git 跟踪文件总数 **1,180**（含首轮已跟踪文件）。

## 4. 公开仓写了什么明白话（让无私有权限的 AI 也清楚）
- **公开仓 `README.md` 新增顶部「## 0. 公开仓与私有研究仓的分工与同步状态（换电脑 / 换 AI 必读）」对照表**：
  - 两仓地址与可见性、定位（交付面 vs 研究执行工作台）；
  - 各自「放什么 / 不放什么」（写清公开仓故意不含 104 家完整草稿正文与 `research_kit`/`periodic_review.py` 源码，私有仓故意不含 PDF/`raw/`/`output/`）；
  - 当前同步状态（`5911b60` / `v2.1.0-research-2026-12-27` / 1,180 文件）；
  - 三种角色的拿取方式（只克隆公开仓、有权限克隆私有仓的换机细节、无私有权限外部 AI 的边界）与**严禁反向搬运私有正文到公开仓**。
- **新增 `AI_HANDOFF/update_private_manifest.py` 与产物 `AI_HANDOFF/private_repo_manifest.json`**：
  - 只含私有仓已跟踪文件的 `path` / `size` / `blob_sha` 与 commit/tag（共 1,180 条，181,208 bytes），**不含任何正文**；脚本校验 `origin` 必须含 `guanqi-research` 且拒绝收录 `.pdf`/`raw/`/`audit/text/`。
  - 作用：像未登录 GitHub 的 ChatGPT 网页这类只能看公开链接的 AI，打不开私有仓（404），但能通过这个 manifest 知道私有仓有哪些文件、同步到了哪个 commit，从而不会瞎猜或谎称读到了私有正文。
- 同步更新：`AI_HANDOFF/PROTOCOL.md`（新增「私有仓改动的额外同步纪律」，要求以后私有仓改完就推，不再攒上千文件）、`CURRENT_STATE.md`（私有仓行更新为 `5911b60`，待办第 2 项改为持续同步纪律）、`REPO_MAP.md`（架构图/表格更新、补无私有权限 AI 使用 manifest 一节）、`AUDIT_2026-12-27.md`（P5 行追加解决注记，保留原发现记录）、`CHANGELOG.md`（v2.6.5）。新增本条 `entries/` 记录并更新 `HANDOFF_LOG.md` / `registry.json`（共 **13** 篇），重跑 `build_html.py` 刷新在线交接页。
- 测试：`tests/test_dsm_pipeline.py` 的 `test_09` 追加 manifest 契约（commit 40 位 hex、计数一致、无 PDF/raw/text 路径、`CURRENT_STATE` 含该 commit 短 sha 等），本地仓库 `unittest` **9 项 OK**（测试总数未增加，扩展在原 test_09 内）。

## 5. 验证与遗留
- 私有仓推送结果已实测（commit `5911b60`、tag `v2.1.0-research-2026-12-27`、远端 `private`、本地 clean）。私有仓 `pytest tests -q` 105 passed（本机有 `output/` 产物；干净 clone 无 `output/` 的实测与补齐见下条 `20261227-audit-hardening`）。
- 公开仓推送与验收（事后补登，避免只留在聊天里）：
  - 文档提交 `1b5ba12`（v2.6.5）→ `a4f308e`（REPO_MAP 编号修正）→ 流水线提交 `610a017`；
  - `daily-delivery.yml` run [`52044686009`](https://github.com/logic77lhl/china-quality-equity-research/actions/runs/52044686009)（headSha `a4f308e`，18s，成功，CI 内 unittest 9 项通过）；
  - 线上验收：交接页 `https://logic77lhl.github.io/china-quality-equity-research/本期交付/AI协作与交接记录.html` HTTP 200（`ENTRY_COUNT = 13`、`data-eid="20261227-private-sync-boundary"`），首页 200 且含交接入口。
- 仍然存在的客观边界（**不是故障，是设计**）：① 原始 PDF 与 `output/` 不在任何 GitHub 仓，换机必须重采或拷贝；② 无私有权限 AI 无法读取私有仓正文，只能用公开摘要与目录清单（后续已加精简摘要并强化校验，见下条）。
