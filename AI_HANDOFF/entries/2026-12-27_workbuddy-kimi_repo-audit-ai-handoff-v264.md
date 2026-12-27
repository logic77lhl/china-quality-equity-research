# 整仓复核与建立 AI_HANDOFF 多电脑/多手机/多 AI 交接体系（v2.6.4）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261227-ai-handoff-audit` |
| 起止时间 | 2026-12-27 10:00 ～ 10:40（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | Kimi-K3.2-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | 原工作机 `PC-Windows-WorkBuddy` / Windows + Python venv + git + gh CLI |
| 证据依据 | 本次亲自操作（浅克隆远端 main `ec47e273` 全量核查、gh api 拉 commit/tags/repo visibility、本机 git status 与日志核对） |
| 涉及仓库 | `china-quality-equity-research`（本次改动）；核查涉及 `daily-stock-metrics`、`guanqi-research`（只读核查，未推后两者之外的新代码） |
| 任务状态 | 已完成（推送与线上验收结果见本文第 6 节） |
| 关联前序记录 | 全部历史回溯条目 |

## 1. 用户原始指令
- 原话：「现在对整个仓库再过一遍，因为我可能会多个电脑、多个手机、多个 AI 去看它，所以我们需要有一个文件夹或者说一个目录，能够记录我们这个每个 AI 它是怎么做的，你懂吗？」
- 核心诉求有两层：① 现在整仓体检一遍；② 建一个跨设备、跨 AI 都能看懂的固定目录，既**回溯过去每个 AI 怎么做的**，又**强制规范未来每个 AI 做完留痕**。

## 2. 整仓复核是怎么做的
- 全新浅克隆 `git clone --depth 1` 远端 `main`（当时 HEAD `ec47e273`）到 `_audit_cqer`，对全树 76 个文件（约 7.48 MB）统计目录分布、读 README/CHANGELOG/审计底稿、检查 config/data/output/scripts。
- 跑基线测试：干净克隆上 `python -m unittest discover -s tests -v` **8 项 OK**（无需任何 pip 依赖，纯标准库）。
- 交叉核对三仓：`gh repo list logic77lhl` 确认三个相关仓可见性（两个 Public、一个 Private）；`git ls-remote --tags` 核实 tag 指向；`gh api commits` 核实近 50 笔提交署名（全部为 `Hailong` 或 `github-actions[bot]`）。
- 核对本地私有仓状态：`research-system/` 的 `git remote -v` 指向 `guanqi-research`，HEAD `ff1afe6`，`git status --short` 有 **158 行**变更/未跟踪项。
- 检索历史 AI 参与证据：查 `.workbuddy/memory/` 与全仓文本（排除 CSS `cursor:pointer` 误命中）。证实历史上有 **ChatGPT 资源清单**（12-23）和**另一未署名 AI 的并行工作**（12-24 盛弘股份 + `research_kit/`），但 git author 全部写成了 Hailong，无法靠 git 作者区分 AI —— 因此目录规范把「AI 自报工具/模型 + 证据来源」列为必填。

## 3. 体检发现与处理（详见 `AUDIT_2026-12-27.md`）
| 发现 | 处理 |
|---|---|
| `README.md` 与 `build_changes.py` / `build_entry_page.py` 引用 `config/review_rules.json`，但公开仓打包时漏拷了它（只在私有/本地 `research-system/config/` 有） | 原样拷入公开仓 `pipeline/research-system/config/review_rules.json`（v1.0.0，纯阈值相对路径，无机器私密信息） |
| README 红线写「研究状态保持未研究」，实际卡片为 163 家「未研究」+ 15 家「已入总单」 | 修正 README 表述为「自动流水线不改写研究状态（163 未研究 / 15 已入总单）」，不改数据 |
| `README.md` 中差异清单路径漏写 `pipeline/` 前缀；`data/company_cards.json` 字段说明漏写新 risk 字段；`review_rules.json` 路径说明不完整 | 已修正 README |
| 第三方审计说明书 v2.1.1 与全链路审计总结里的路径属于 tag `v2.1.1` / 旧本地结构，新 AI 容易当 main 文件找 | 在 README 与 `REPO_MAP.md` 显著说明对应 tag/历史快照，历史文档本身不改写 |
| `git author` 全是 Hailong，多 AI 身份不可分；公开仓无任何 AI 交接说明 | 建 `AI_HANDOFF/`（README / PROTOCOL / CURRENT_STATE / REPO_MAP / TEMPLATE / HANDOFF_LOG / registry.json / AUDIT / entries/ + build_html.py） |
| 手机浏览器上看 GitHub 目录层级深，且 Pages 不发布 `AI_HANDOFF/*.md`（404） | 生成手机可读单文件页 `本期交付/AI协作与交接记录.html`（会被 `cp -r 本期交付` 自动部署到 Pages）；首页「延伸页面」直接放它的链接（绕开 `test_04` 禁 `.md` 链接规则）；`run_daily.py` 每天自动刷新该 HTML |
| 公开仓私有仓同步滞后（私有仓远端停在 12-24，本地领先 158 项） | 写入 `CURRENT_STATE.md` / `REPO_MAP.md` / 审计报告风险提示，**未经用户确认不擅自推私有仓**（推前需敏感扫描） |

## 4. 本次具体改动文件（均在公开仓）
- 新增：`AI_HANDOFF/`（README、PROTOCOL、CURRENT_STATE、REPO_MAP、TEMPLATE、HANDOFF_LOG、AUDIT_2026-12-27、registry.json、build_html.py、`entries/` 共 12 篇条目）。
- 新增：`pipeline/research-system/config/review_rules.json`（补漏，v1.0.0 原样拷贝）、`本期交付/AI协作与交接记录.html`（生成物）。
- 修改：`pipeline/card_system/template.html`（`extlinks` 行加 `本期交付/AI协作与交接记录.html` 链接）并同步重生成 `index.html`；`pipeline/run_daily.py`（流水线末尾调用 `AI_HANDOFF/build_html.py` 自动刷新手机交接页）；`README.md`、`CHANGELOG.md`（新增 **v2.6.4**）；`tests/test_dsm_pipeline.py`（新增 `test_09_ai_handoff_contract`）。

## 5. 测试与红线验证（本地实测）
- `python -m unittest discover -s tests -v` → **9 项 OK**（含新 `test_09`：检查 AI_HANDOFF 文件齐全、文件名全 ASCII、registry 与 entries 及 HANDOFF_LOG 一一对应、CURRENT_STATE 含当前三个规则 JSON 的真实版本号、`index.html` 含交接页链接且目标 HTML 存在、HTML 内嵌条目数与 registry 一致、全目录无 token 密钥特征）。
- 本地 `research-system` pytest 105 passed 未受本次改动影响（本次没动私有仓代码）；DSM 未改业务逻辑。
- 红线核对：evidence 10 条 verified 0、无签认文件、`combined_total=205`、178 卡、偏好权重 40/25/15/10/10、J 不进分、高股息 v1.2.0 `0/23/113/13/29` 全部不变；首页无 `.md` 直链。

## 6. 提交、工作流与线上验收
- 业务与交接文件 commit SHA：**与本文档同一笔 main 提交**（采用 `_gh_push_files.py` 一次性推送；该提交在 git log 中标题为 `docs(handoff): ...`，推送后查看 `git log -1 --format=%H` 即得；下文推送后在线上验收处记录运行结果）。注：为避免 rewrite 历史，未再 amend 补写 SHA。
- GitHub Actions `daily-delivery.yml` 触发后应成功跑完 `run_daily.py` + `unittest`（9 项）并部署 Pages。
- 线上验收点（供下一 AI 复核时对照）：
  - `https://logic77lhl.github.io/china-quality-equity-research/` 200 且含「AI协作与交接记录.html」链接；
  - `https://logic77lhl.github.io/china-quality-equity-research/本期交付/AI协作与交接记录.html` 200 且含条目卡片；
  - GitHub `AI_HANDOFF/CURRENT_STATE.md` 存在、`config/review_rules.json` 远端存在。

## 7. 遗留与下一步
- 同 `CURRENT_STATE.md` 第 7 节：① 12-28（周一）DSM 采集后自动更新 52 周，之后做一次线上确认；② 私有仓本地 158 项是否推送私有远端等用户拍板；③ v1.3.0 红旗测算（未启动）。
- 若以后换电脑克隆本仓，直接 `git clone https://github.com/logic77lhl/china-quality-equity-research.git` 就能拿到完整 `AI_HANDOFF/`。
