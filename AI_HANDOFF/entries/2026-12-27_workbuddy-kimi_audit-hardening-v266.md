# 第三方独立复核后的交接链路加固（v2.6.6）：私有仓依赖/红线检查、清单校验与摘要、幂等/LF 行尾

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261227-audit-hardening` |
| 起止时间 | 2026-12-27 12:58 ～ 13:15（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | Kimi-K3.2-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | 原工作机 `PC-Windows-WorkBuddy` / Windows + Python venv + git + gh CLI |
| 证据依据 | 用户转贴的第三方复核报告（两份内容相同的 `share-html` 粘贴文本，共 98,162 bytes）；本机逐项实测、干净 clone 重跑与远端 API 核验 |
| 涉及仓库 | `logic77lhl/guanqi-research`（Private，加固并推送）、`logic77lhl/china-quality-equity-research`（Public，修复并推送部署） |
| 任务状态 | 已完成并上线（公开仓 `8f3633d8` → CI `22d73ec6`，run `52061165214` 成功；本地 9 项 OK） |
| 关联前序记录 | `20261227-private-sync-boundary` |

## 1. 触发与逐项核实

用户未附文字，直接转贴第三方对 v2.6.5 的只读复核报告。报告肯定“私有内容未漏、说明与在线页真实上线”，同时指出 6 类问题。本机逐项核实结果：

- **属实**：私有仓原来没有 `requirements.txt` / `pyproject.toml` / `.github/`；`update_private_manifest.py` 原先把 `visibility` 写死为 `"private"`、origin 只做子串匹配、tag 不校验真假、不检查工作区/分支/远端是否同步；公开仓无 `.gitattributes`，多个文本是 CRLF，`build_cards.py` 每次改 `generated`、`build_html.py` 每次写 `datetime.now()`，导致同数据也会产生时间戳提交；条目 13 只用“见当次汇报”而未写公开 commit/run；`AUDIT` 第 5 节仍写“先解决 P5”；README 第 0 节把公开配置写成根目录 `config/*.json`；`v2.1.1` 布局不够明确；17 个 `audit/*.txt` 摘录是允许入库的小片段而非全文。
- **实测确认**：把私有仓 clone 到干净目录（只有 git 跟踪文件，无 `output/`）并用本机 venv 跑 `pytest tests -q`：**53 passed / 13 failed / 39 errors（105 项）**，失败/报错均因缺本地 `output/` 产物（`research_queue.json`、`periodic_review/*`、`dividend_review/*`、`system_state.json` 等）；本机带 `output/` 时仍 **105 passed**。不能把本机 105 passed 当作干净 clone 结果。
- **边界判断**：`output/` 108MB 含接口缓存，不适合入库，因此不把输出快照塞回仓库；改为在 README 写清差异，并让 CI 只做静态红线/语法检查，不伪装成全量测试通过。

## 2. 私有仓加固（`guanqi-research`）

- 提交 **`db54c82c6ca016db186058d8e6c812b43f55d8d6`**（`5911b60` 之后 4 个文件，跟踪文件 1,180 → **1,183**），新 tag **`v2.1.1-research-2026-12-27`**（保留旧 tag `v2.1.0-research-2026-12-27` 指向 `5911b60`）。
- 新增：
  - `requirements.txt`：`pytest>=8.0`、`requests>=2.31`、`pypdf>=4.0`、`pymupdf>=1.24`（Pillow 截图可选）；每台机器重建 venv，不跨系统复用。
  - `scripts/pre_sync_check.py`（纯标准库）：扫描 git 已跟踪 + 未忽略新增文件的密钥特征/密钥赋值，拦截 PDF / raw / audit/text / output / screenshots / venv / pycache / `.env*` / key / pem，检查 `data/evidence.jsonl` 恰 10 行且 `verified` 全 0、无 `evidence_signoff.jsonl`；支持 `--compile` 与 `--run-tests`。
  - `.github/workflows/redline-check.yml`：每次 push/PR 跑 `pre_sync_check.py --compile`（不依赖 `output/`；明确只做静态红线与语法，不跑需本地 `output/` 的 105 项 pytest）。
  - 私有仓 README 补充依赖安装、干净 clone 实测（53/13/39 与原因）、CI 定位、17 个 `audit/*.txt` 摘录的边界说明。
- 验证：本机 `pre_sync_check.py --compile` → `PRE_SYNC_CHECK OK files=1183 secrets=0 forbidden=0 evidence_lines=10 verified=0`；本机 `pytest tests -q` → **105 passed**（17.82s）；`git status` 干净；远端 `main` 与 tag 均为 `db54c82c...`、`visibility=private`。

## 3. 公开仓加固（`china-quality-equity-research`，v2.6.6）

- **清单脚本严格校验**（`AI_HANDOFF/update_private_manifest.py`）：
  - origin 规范化后精确等于 `github.com/logic77lhl/guanqi-research`；
  - 要求工作区干净、当前分支 `main`（拒 detached HEAD）、`--tag` 必填且本地/远端均指向同一 HEAD（`git ls-remote` 校验；本机网络握手失败时回退 `gh api repos/.../commits/{main|tag}`，仍为 GitHub 远端真实状态并写入 `summary.remote_verified.method`）；
  - `visibility` 用 `gh api repos/... --jq .visibility` 实时查询并强制 `private`，不再写死；
  - 禁入路径扩至 PDF/raw/audit text/output/screenshots/venv/pycache/env/key/pem；
  - 顶层加 `summary`（目录/扩展名计数、关键入口存在性、远端核验、`contains_private_body=false`），并新增精简文件 **`private_repo_summary.json`（2,567 bytes）** 给外部 AI 先读；完整清单 `private_repo_manifest.json` 为 183,196 bytes / 1,183 条 / commit `db54c82c` / tag `v2.1.1-research-2026-12-27`。
- **幂等与行尾**：
  - `pipeline/card_system/build_cards.py`：除 `generated` 外与现有 `data/company_cards.json` 完全一致时沿用旧 `generated`；`build_cards.py` 与 `AI_HANDOFF/build_html.py` 写文件固定 `newline="\n"`；
  - `AI_HANDOFF/build_html.py` 去掉 `datetime.now()`，页头改为「最新条目时段」（取自最新 entry），生成结果确定；
  - 新增 `.gitattributes`（`* text=auto eol=lf`，`.cmd/.bat/.ps1` 保持 CRLF）并统一公开仓文本为 LF（首次提交含一次性行尾归一 diff；CI 首个提交仅自动把 `本期交付/季度更新.cmd` 归一到 CRLF 9 行，之后同数据应无变更）。
- **文档对账**：README `config/*.json` 路径改为 `pipeline/research-system/config/*.json`，补依赖安装、干净 clone 测试差异、`v2.1.1` 推荐目录树（`github_repo/` 两份旧雷达克隆/ worktree 固定 `v2.1.1`，不要混用公开仓 main）；条目 13 补真实公开 commit `1b5ba12`→`a4f308e`→CI `610a017`、run `52044686009`、线上 200 验收，并修正起止时间；`AUDIT` 第 5 节 P5 陈旧表述已改为已解决；`PROTOCOL` 同步纪律补 `--tag`、严格校验与干净 clone 测试口径；`CURRENT_STATE` 更新到 v2.6.6 / 私有 `db54c82c`。
- **测试扩展**：`tests/test_dsm_pipeline.py` `test_09` 新增 summary/精简摘要一致性、tag/commit/remote_verified、`README.md` 与 `CURRENT_STATE.md` 同时含 commit 短 sha 与 tag、更宽禁入路径、精简摘要 <6000 bytes；本地 `unittest discover -s tests -v` **9 项 OK**。

## 4. 上线验收（公开仓 v2.6.6）

- 公开仓加固提交 **`8f3633d866f0acaca91eede5a4cab032f23c3945`**（66 文件改动/行尾归一、98 文件入清单）→ `daily-delivery.yml` run **`52061165214`**（headSha `8f3633d8`，`update` 作业 19s，**success**，CI 内 9 项 unittest OK）→ 流水线提交 **`22d73ec66079e094f2e9c8a3e2ca5753fc1a08ab`**（仅 `.cmd` 行尾归一）。
- 线上复核：Pages 交接页 HTTP 200、`ENTRY_COUNT` 与本条登记后的条目数一致、含 `data-eid`；首页含交接入口；远端 `README.md` 第 0 节、`private_repo_summary.json`、`private_repo_manifest.json` 均可访问且与本地一致。
- 本条目本身及 registry / HANDOFF_LOG / CURRENT_STATE 最终提交与对应 run 记录见 `registry.json` 的 `commits` 与 Actions 页面（登记提交会再触发一次 CI，不再追写无限循环）。

## 5. 未解决与边界（如实记录）

- 私有仓全套 `pytest tests -q` 仍依赖本机 `output/`（未入库）；干净 clone 只有 53 passed / 13 failed / 39 errors，需从原机拷贝 `output/` 或重建才能到 105 passed；CI 只跑静态红线与语法，不宣称全量测试绿。
- `output/` 与 `raw/` 原始 PDF 仍只在本机，换机需要拷贝或重采；这是有意的数据许可与体积边界，不是同步遗漏。
- 未改任何业务规则、卡片数据、偏好权重或冻结台账；公开仓后续每日自动流水线不受影响。
