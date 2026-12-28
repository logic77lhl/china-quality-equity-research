# PROTOCOL — 多 AI / 多设备协作规范（动手改项目者必守）

## 0. 适用范围

本规范适用于在本项目相关仓库上做任何代码、规则、配置、数据、文档改动的 AI（WorkBuddy、Claude Code、OpenCode、ChatGPT/Codex、Cursor、Gemini CLI、DeepSeek 等）和人类。纯只读问答可以不写 `entries/`，但如果产出了新结论或纠错，建议也留一条记录。

## 1. 三个仓库先认清（防止推错地方）

| 仓库 | 可见性 | 用途 | 严禁行为 |
|---|---|---|---|
| `logic77lhl/china-quality-equity-research` | **PUBLIC 公开** | 当前主交付仓（观企公司卡片工作台 v2.x、GitHub Pages 在线站点） | 推私有底稿、草稿台账、PDF 原文、未脱敏路径配置、任何密钥 |
| `logic77lhl/daily-stock-metrics` | **PUBLIC 公开** | DSM 行情/财务采集仓（metrics、fundamentals、cashflow、balance、income、sbc），写好 DONE 后自动触发观企 | 乱改触发链、删 DONE 防重、把测试写成依赖内网/本地盘路径 |
| `logic77lhl/guanqi-research` | **PRIVATE 私有** | 观企研究执行工作台（A–H 深研、草稿台账、`research_kit/` 产线、`periodic_review.py` 季度复核） | 推原始 PDF（`raw/`）、全文提取件、截图、token；未做安全扫描就 push |

注意：GitHub 上 `v2.1.1` 标签属于公开仓早期「估值提醒雷达」结构（指向 `f95f65a`），当前 `main` 已在 v2.2（`544da2c`）被替换为观企季度交付面，后续演进为 v2.4.0 公司卡片目录。`本期交付/第三方审计说明书-china-quality-equity-research-v2.1.1.md` 里的 `data/snapshots/`、`docs/03-valuation-alert/` 等路径**属于 tag `v2.1.1`，不属于当前 main**。DSM 仓另有 tag `pre-simplify`（`4858c323`）。

## 2. 绝对红线（改任何一条都必须先问用户，且须升版本、改测试、出差异说明）

1. **证据台账**：`pipeline/research-system/data/evidence.jsonl` 固定 **10 条、`verified=0`**；**绝不创建** `evidence_signoff.jsonl`（`total_signed=0`）。网页待办勾选只写浏览器 `localStorage`，绝不回写台账。
2. **任务卡与公司卡片口径区分**：
   - 研究任务卡：初筛 `total=146` + 增补 P1 `59` = **`combined_total=205`**（见 `pipeline/research-system/output/research_queue.json` 与 `test_03`）。
   - 公司卡片：**178 家**（`data/company_cards.json` `total=178`，`research_status` 当前为 163 家「未研究」+ 15 家「已入总单」，自动流水线不改写它）。
   - DSM 抓取缓存：`income.csv`、`balance.csv` 等抓的是 **448 个代码**（含扩展观察池），映射到公开仓 178 张卡时只取交集。**178 ≠ 205 ≠ 448**。
3. **观企偏好分**（`pref_meta` / `PREF_WEIGHTS`）：质量 **40%** / 估值 **25%** / 股东回报 **15%** / 成长 **10%** / 季报健康 **10%**；各子项为 178 家内百分位，缺失记 50 中性；**J 信号不进偏好分**。任何新派生指标（FCF、净现金、EBIT、减值、SBC、52 周回撤）默认只做展示，**不进偏好分、不改高股息等级**。
4. **价格层 J 信号**：`market_review_rules.json` **v2.0.0**，KDJ(9,3,3)、`min_bars=120`，只看日/周/月 J（日线 J<20 超卖、三周期共振新低 J<0、日 J>80 超买），月线/周线红黄绿已撤销。蓝=超卖观察、紫=共振新低、橙=超买、灰=中性/数据不足，与季报红/黄/绿两套色系不混用。**J 超卖 ≠ 买点**，财报层与价格层并列、不叠加为单一分数。
5. **边界表述**：全仓不输出买卖建议、目标价、仓位指令（注意 `test_04` 禁用词：`目标价：`、`目标价为`、`买入目标` 等；写说明文字时用「不输出买卖建议、目标价」整体表述会被豁免）。高股息页的「条件化观察阈值 = 主锚 DPS ÷ 6%」「隐含要求回报率」均不是目标价。
6. **高股息规则版本纪律**：当前 `dividend_review_rules.json` **v1.2.0**，基线分布 **A 0 / B1 23（near 4 / far 19）/ B2 113（near 16）/ C 13 / D 29**、`ocf_basis={"actual":168}`、`implied_below_req=82`。改动阈值、否决项或增删红旗必须升版本（如 v1.3.0）+ 重算全部四件套产物（JSON/CSV/MD/HTML，并同步 `本期交付/`）+ 更新 `test_06` 与本地 `research-system/tests/test_dividend_review.py` + 写差异清单（放 `pipeline/research-system/docs/`）。只加展示列不动判定可参照 v2.6.3（不升规则版本，但要写 CHANGELOG 与 handoff 记录）。
7. **缺失值语义**：缺失一律显示「—」（None），**不当 0**。唯一例外：SBC 的 `status="none"`（2025 年报附注明示「不适用/无」或相关影响披露不适用）记 `0.0`；`unparsed`（有提及未识别，如 920982）与 `missing`（无 2025 年报，如 001232）必须留空。金融业 10 家（7 银行 601838/600036/002142/600926/600919/601009/601128 + 3 保险 601628/601601/601319，资产负债表模板 B/I/S）EBIT/利息保障、FCF、净现金、流动比率不适用（None），但减值/OCF/总资产/净资产照常展示。
8. **首页与产物生成纪律**：`index.html` 与 `data/company_cards.json` 由 `pipeline/card_system/build_cards.py` + `template.html` 生成，**不要手改完模板不同步**。`index.html` 不得出现任何 `href="...md"` 直链（`test_04` 强校验）；链接到 GitHub 目录请用 `https://github.com/.../tree/main/AI_HANDOFF`，链接到在线可读页请用 `本期交付/AI协作与交接记录.html`。

## 3. 身份与设备署名规范（本目录存在的核心理由）

每条记录必须写明以下字段（写在 entry 文件头表格和 `registry.json` 里）：

- `ai_tool`：客户端/工具名，例如 `WorkBuddy`、`Claude Code`、`OpenCode`、`ChatGPT`、`Cursor`、`Kimi`、`DeepSeek`；确实不知道写 `"unknown"`。
- `model`：底层模型，例如 `Kimi-K3.2-Flash`、`Claude Sonnet 4.5`、`GPT-5`；界面没显示就写 `"未显示/unknown"`，**不要猜**。
- `device_label`：用户给设备起的别名（如 `PC-Windows-主机`、`Laptop-Mac`、`Phone-iPhone-浏览器`）。不要写含用户名/公司信息的私密路径，不要写硬件序列号。
- `os_env`：操作系统与关键运行环境一句话（如 `Windows 11 / Python 3.13 venv / git + gh CLI`）。
- `evidence_basis`：本条记录的依据（如「本次会话实际操作」「本机 `.workbuddy/memory/2026-12-24.md` 日志 + commit `xxx`」）。**区分「我亲自做的」和「我从日志看到另一个 AI 做的」**。

## 4. 记录命名与四步登记法

### 文件名规范（全 ASCII，小写）
```
AI_HANDOFF/entries/YYYY-MM-DD_<ai-tool>-<model-short>_<任务slug>.md
```
示例：`2026-12-28_workbuddy-kimi_drawdown52-live-check.md`、`2026-12-29_claude-sonnet_div-v130-draft.md`。同一天同一工具多篇加 `-02` 或 `-HHMM`。文件内容用中文 UTF-8。

### 四步登记（漏一步 `test_09` 会报错）
1. 复制 `TEMPLATE.md` 到 `entries/<新文件名>.md`，填全各节（无内容的小节写「无」，不要删掉模板结构）。
2. 在 `HANDOFF_LOG.md` 表格**最上方（倒序）**插入一行，并在 `registry.json` 的 `entries` 数组追加一个对象（字段与现有条目保持一致，`entry_file` 为相对 `AI_HANDOFF/` 的路径如 `entries/xxx.md`）。
3. 若规则版本、测试数、覆盖率、最新 commit、下一步事项发生变化，同步更新 `CURRENT_STATE.md`；若协作中正在做长任务，先在 `CURRENT_STATE.md` 的「进行中任务登记」写一行（开始时间、设备、AI、改什么），完成后移除。
4. 运行以下两条命令并确认通过：
   ```bash
   python AI_HANDOFF/build_html.py
   python -m unittest discover -s tests -v
   ```
   （若改了高股息或本地私有产线，还要跑本地私有仓 `research-system` 的 `pytest tests -q`，并在记录里写清在哪台机器哪个目录跑的、结果多少。）

### 私有仓改动的额外同步纪律（防止多机断档）
- 如果你在本地 `research-system/`（私有仓 `logic77lhl/guanqi-research` 的 clone）改了代码、测试、配置或新增研究档案，**提交并测试通过后应同时推送到私有仓 `main`**（不要像 12-24～12-27 那样在本地积压 1000+ 文件却不推）。推前照例做密钥扫描并检查 `.gitignore`（PDF、`raw/`、`audit/text/`、`output/`、截图绝不入库）。
- 推完私有仓后，回到公开仓更新交接记录时：**entry 里只写摘要、文件路径计数和私有 commit SHA，不复制私有草稿正文/台账内容到公开仓**；运行 `python AI_HANDOFF/update_private_manifest.py --repo-dir <私有仓本地路径> --tag <已推送且指向 HEAD 的 tag>` 同时刷新 `private_repo_manifest.json`（完整路径清单，约 183KB）与 `private_repo_summary.json`（约 2–3KB 精简摘要，给外部 AI 先读）。脚本会强制校验：origin 精确等于 `github.com/logic77lhl/guanqi-research`、工作区干净且在 `main`、远端 `main` 与 tag 均指向本地 HEAD、GitHub 实时可见性为 `private`。私有仓推前先跑 `python scripts/pre_sync_check.py --compile`（密钥/禁入路径/台账/语法）；干净 clone 缺 `output/` 时全套 pytest 不完整，如实记录，不要把本机 105 passed 说成干净 clone 结果。
- 诚实原则：你所在环境若打不开私有仓（`github.com/logic77lhl/guanqi-research` 返回 404），说明没有私有仓权限。这时只能引用公开仓的摘要与 manifest，**禁止编造私有仓里的具体数值**。

## 5. 提交、推送与多机并发（极易踩坑）

1. **远端 `main` 会被 GitHub Actions 自动提交**：每次 `daily-delivery.yml` 成功都会以 `github-actions[bot]` 提交 `daily delivery ...`。
   - 用普通 git：`git pull --rebase origin main` 后再 `git push`；**禁止 `--force` 覆盖 main，禁止 `--amend` 已推送提交，禁止破坏性 `reset --hard` 丢远端提交**。
   - 用本项目的 Git Data API 推送脚本 `_gh_push_files.py`（在工作区根目录，不入库）：它会比较远端 `main` 的 tree 只提交有差异的文件并处理竞态重试；清单文件只放真正改过的文件路径，**不要全量覆盖整个 `data/` 或 `本期交付/`**，以免把别的机器刚推的新产物用旧本地副本盖掉。
2. **推荐「两笔提交法」方便追溯业务 commit SHA**：
   - 第一笔推业务改动（代码/规则/数据/首页模板等），记下业务 commit SHA。
   - 写 `AI_HANDOFF/` 记录（把刚拿到的业务 commit SHA、workflow run URL、线上验收结果写进去），再推第二笔 `docs(handoff): <日期> <任务>（<AI工具/模型>）`。
   - 若业务与记录放在同一笔提交，entry 里 `commit_sha` 写 `"见本文件所在提交（git log 查询）"`，**不要瞎编 SHA**；下次接手者也不要去 rewrite 历史补它。
3. **CI 自动联动**：改完推 `main` 后，如影响线上页面或数据，手动触发一次 `daily-delivery.yml` 并看结果：
   ```bash
   gh workflow run daily-delivery.yml --repo logic77lhl/china-quality-equity-research --ref main
   gh run list --repo logic77lhl/china-quality-equity-research --workflow daily-delivery.yml --limit 1
   ```
   验收线上时用带时间戳参数的 `urllib`/curl 请求，避免 CDN 缓存误判（`build_cards.py` 拉 DSM CSV 也是优先走 Contents API 而非 raw CDN，原因见 commit `8ba29a5`）。
4. **手机端 / 无 Python 环境设备的边界**：纯手机浏览器 AI 适合做只读审阅、写 Markdown 记录、通过 GitHub API 提小改动并触发 Actions；**不要在没有跑测试的环境里声称「测试已通过」**。可以在记录里写「未在本地跑测试（手机端），交由 GitHub Actions `daily-delivery.yml` 的 unittest 步骤验证」，并等 CI 绿了再关闭事项。

## 6. 本机 Windows 环境备注（仅适用于原工作机 `D:\workbuddy\2026-12-23-14-26-56`，其他电脑不要照搬）

以下为该台 Windows 机器实测环境约束（来自用户长期记忆，换电脑后未必成立）：
- Python 虚拟环境：工作区 `./.venv/Scripts/python.exe`（含 pandas/pymupdf/pytest/requests）；托管 Python `C:\Users\user\.workbuddy\binaries\python\versions\3.13.12\python.exe`。
- 装包用 `C:\Users\user\.local\bin\uv.exe` + 清华镜像，裸 `pip install` 曾静默失败；装完必须实际 import 验证。
- 本机 Bash 缺部分 coreutils，PowerShell 直接调用 stdout 捕获可能为空；含中文 `.ps1` 必须带 UTF-8 BOM。新电脑应先实测再套用。

## 7. 外部连接器（MCP）使用规范（2026-12-28 实测接入）

已验证可用连接器：**GitHub**（`github`）、**腾讯自选股**（`westock-mcp`）、**通达信**（`tdx-connector`）、**智能体邮箱**（`agent-mail`）。连接成功后优先用于以下场景，但所有业务红线不变。

### 7.1 GitHub MCP（跨设备读写仓库首选）

- **换电脑 / 手机端 AI 读写**：优先用 `mcp__github__get_file_contents` 读文件、`mcp__github__create_or_update_file` / `mcp__github__push_files` 提交文件，不必 `git clone` 或走本机代理 `git push`（本机 `git fetch` TLS 失败、`raw.githubusercontent.com` 超时、批量 POST blob 偶发 502 均已实测）。
- **无本地测试环境时不得声称测试已通过**：用 GitHub MCP 推改动后，通过 `gh workflow run daily-delivery.yml`（或 `gh api -X POST repos/.../actions/workflows/daily-delivery.yml/dispatches`）触发 CI，由 GitHub Actions 的 `unittest` 步骤验证（GitHub MCP 工具列表不含 workflow dispatch 工具）。
- **权限边界**：只有账号授权且确有私有仓权限的 MCP 会话才可读 `logic77lhl/guanqi-research`；公开仓内容与外部无私有权限 AI 仍只能读公开 `private_repo_summary.json` / `private_repo_manifest.json`，**严禁把私有仓正文、PDF 原文、密钥写进公开仓**。
- 大批量推送优先分批（每批 20～30 个文件）；本地 `git fetch` 失败时**绝不对过期的本地 `origin/main` 执行 `git reset --hard`**（会把工作区退回旧版），应通过 `gh api` 拉 raw 恢复文件。编辑 Markdown 文档时含反引号的内容不要放进 bash 双引号字符串（会被 shell 当命令替换执行），用编辑器精确替换。

### 7.2 行情与技术指标 MCP（自选股 westock / 通达信 tdx）

- **已实测口径一致性**：自选股 `data_technical(group='kdj', codes=...)` 批量返回的 `KDJ_J` 与卡片日 J **178 家中 177 家偏差 ≤0.01**（仅北交所 `920138` 差 1.66）；日线最新收盘、北交所代码（`sh/sz/bj` 前缀）均正常。适合本机交互会话或定时任务里的行情/KDJ 交叉核验与备用通道。
- **自选股 K 线接口的坑**：`data_kline` 单码 `limit=3000` 实测只回 **250 根**，且 `nodes` 为**倒序（最新在前）**；拉更长历史须用 `start`/`end` 日期分段再按时间正序拼接。
- **通达信 K 线**：`tdx_kline` 日线须显式传 `period='4'`，`tqFlag='1'` 前复权，`setcode` 沪 `1` / 深 `0` / 北交所 `2`；单次 `wantNum` 上限 1000，可用 `startxh` 偏移分页。只用 `Open/High/Low/Close/Volume/Amount`，勿用 `Settle/up/down` 等内部字段当价格。
- **冻结规则不因 MCP 改变**：`min_bars=120` 门槛不变（自选股对 92 根的 `920138` 也会给出 J=-8.02，卡片仍须显示「数据不足」）；KDJ 的 J 不进偏好分；`market_review_rules.json` 仍 v2.0.0。
- **禁止输出目标价卡片**：通达信 MCP App 候选卡片含「预测目标价」等，**一律不接、不渲染**。红线：不输出目标价、买卖建议、仓位指令。

### 7.3 公告 / 新闻 / 核查 MCP（westock `data_notice` / tdx `wenda_*`）

- 卡片「要验证的事」内的公告列表来自公开仓 `data/notices.json`（东财公告索引，CI 自动刷新），只是**公开核查线索**，不等于已入正式证据台账（`evidence.jsonl` 仍为 10 行 `verified=0`）。
- 深研核查用 `westock data_notice`（快，`url` 字段常为空）或 `tdx wenda_notice_query` / `wenda_news_query`（带官方 PDF 链接与摘要）。
- **`wenda` 实测坑**：单次耗时约 **20 秒**，且传 `bdate/edate` 后仍可能返回区间外条目——**严禁用 `wenda` 对 178 家做批量抓取**；仅单家按需核查，且必须在本地按返回条目的日期字段二次过滤，查不到就明说查不到、禁止编造。

### 7.4 智能体邮箱（agent-mail）

- 主邮箱 `tuka9202@agent.qq.com`，限额每分钟 10 请求、每天发信 50 封、附件合计 ≤20MB，支持 `body_format='HTML'`。
- `SendMessage` 默认需要用户确认（返回 `CONFIRMATION_REQUIRED` 时须向用户展示摘要并获明确同意后带 `confirmation_token` 重试，**严禁未经同意自动重发**）；无人值守定时发信须用户在自动化任务中显式授权。
- 适合发送每日复核简报 HTML 到用户指定邮箱（**收件邮箱必须由用户提供**，不猜地址），或作为跨设备异步留言通道。

### 7.5 自选股写操作纪律

- `portfolio_watchlist_remove` 实测会忽略 `group_id`、把股票移入「待删除」分组（非物理删除），且不会从自定义组成员列表中清除；移动成员容易造成多组重复。**除非用户明确要求增删自选或设价位提醒，否则不调用写接口**；确需调整时先向用户说明影响并回读核验。本次已同步的分组：`9` =「观企全部卡片」（178 家卡片公司）、`10` =「观企季报核查」（含全部 21 只季报红灯股，另含 2 只对照股）。
