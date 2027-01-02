# REPO_MAP — 仓库地图、目录职责与「别手改自动生成物」清单

## 1. 三仓与本机目录的对应关系

```text
┌─ logic77lhl/daily-stock-metrics (PUBLIC, DSM 采集仓) ────────────────┐
│  每交易日北京 16:35 外部 cron workflow_dispatch（另有 3 档兜底 cron）  │
│  run_all.py 分组采集 → metrics / cashflow / balance / income / 财报缓存 │
│  写 output/YYYY-MM-DD/DONE → gh api dispatch 观企 daily-delivery.yml │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ workflow_dispatch(as_of, dsm_run_id, dsm_sha)
                               ▼
┌─ logic77lhl/china-quality-equity-research (PUBLIC, 本仓, 交付面) ──────┐
│  daily-delivery.yml：run_daily.py → unittest(含 test_01~09) → git push │
│  → GitHub Pages（只部署 index.html、本期交付/、data/company_cards.json）│
└──────────────────────────────────────────────────────────────────────┘

┌─ logic77lhl/guanqi-research (PRIVATE, 研究执行工作台私有仓) ───────────┐
│  远端已同步至 5911b600f2f9（tag v2.1.0-research-2026-12-27，2026-12-27   │
│  补同步 1,138 个文本文件，共 1,180 个跟踪文件）；原电脑本地               │
│  research-system/ 是它的 clone，同步后 0 未提交积压。                    │
│  季度复核脚本 periodic_review.py 在这里（不在公开仓），跑出快照后         │
│  公开仓只消费 output/periodic_review/ 快照与 config/review_rules.json。   │
└──────────────────────────────────────────────────────────────────────┘
```

### 原工作机本地目录映射（`D:\workbuddy\2026-12-23-14-26-56\`）

| 本地目录 | 对应哪个远端 | 角色与注意点 |
|---|---|---|
| `research-system/` | `logic77lhl/guanqi-research`（Private）的 clone | **权威研究产线与本地全量代码所在地**（`scripts/research_kit/`、`scripts/periodic_review.py`、`scripts/quarterly_update.py`、`src/`、`tests/`（105 项 pytest）、`research/<代码>-<名称>/` 共 104 家公司档案与草稿台账）。**已于 2026-12-27 同步到私有远端 `5911b60`（0 未提交积压）**；但 `raw/` PDF、`audit/text/`、`output/` 按 `.gitignore` 仍只留在本机。换机注意：`config.json` 默认假设父目录下有 `github_repo/china-quality-equity-research`（需 tag `v2.1.1`）与 `github_repo/daily-stock-metrics`；`research_kit/pipeline_config` 的 venv 默认 `../.venv/Scripts/python.exe`（非 Windows 同级布局要改） |
| `_audit_cqer/`（本次新建）/ 以后直接 `git clone` 的目录 | `logic77lhl/china-quality-equity-research`（Public） | **推荐以后各台电脑直接 clone 公开仓改**，改完 push / 推 PR；不要长期维护一个手工复制 `_stage2` |
| `_stage2/` | 同上（早期手工暂存目录） | v2.6.x 过程中用于拼 `_gh_push_files.py` 推送清单的镜像；内容与远端容易有时差，优先用正规 clone |
| `_dsm_work/` | `logic77lhl/daily-stock-metrics`（Public）的干净 clone | DSM 改代码/推 `income.csv`、`sbc.csv` 的地方（注意根目录另有一个旧 `github_repo/daily-stock-metrics` 有未提交污染，别用） |
| 根目录 `card_system/` | 公开仓 `pipeline/card_system/` 的开发副本 | 与公开仓基本一致；**以公开仓 `pipeline/card_system/` 为准** |
| `_archive/2026-12-27-wrapup/` | 不入库 | 本轮 SBC 抽取脚本、年报 PDF（约 251MB）与提取文本（约 87MB）中间产物归档（只移未删），以及 52 周预演 JSON |

## 2. 无私有权限的设备/AI 怎么看私有仓「目录」（看不到正文的替代方案）

- 公开仓里的 [`AI_HANDOFF/private_repo_manifest.json`](private_repo_manifest.json) 记录私有仓已同步到的 `commit`、`tag`、可见性（`private`）、`file_count`（当前 1,180）与每个文件的 `path` / `size` / `blob_sha`，**不含任何文件正文**。
- 它由 `AI_HANDOFF/update_private_manifest.py` 在能访问私有仓本地 clone 的机器上生成（自动校验 origin 指向 `guanqi-research`、拒绝收录 `.pdf` / `raw/` / `audit/text/`）。每次私有仓有新同步就重跑一次，与 handoff 记录一起推到公开仓。
- 若一个外部 AI 问「私有仓里有没有 `scripts/periodic_review.py`、上次改到哪版」，让它查这个 manifest；若它问「把私有仓里 300693 的草稿台账内容贴出来」，而它没有私有仓权限，它应当明确说无法读取，而不是根据摘要编造。

## 3. 本仓（公开仓）目录职责

```text
.github/workflows/
  daily-delivery.yml                  # 每日：DSM 推送 + 手动 + 兜底 cron，跑流水线 + 单测 + 部署 Pages
  screening-refresh.yml               # 每年 5 月 1 日 + 手动：全市场初筛年度刷新（抓新一年年报 → 重算 → 提交 → 触发 daily-delivery）
pipeline/
  run_daily.py                        # 流水线编排（标准库）：dsm_daily 价格层 → build_cards 卡片 → dividend_review → 同步本期交付 → AI_HANDOFF HTML
  screening/                          # 全市场初筛（可复现模块：快照 data/ → screen.py 重算 → build_page.py 渲染）
    config/rules.json                 # 三市场门槛、评分权重、滚动窗口定义、年度刷新规则（手写源文件）
    scripts/fetch.py                  # 抓取层：东财公开接口 + 新浪现价 + 腾讯不复权 K 线，按年增量更新快照
    scripts/screen.py                 # 计算层：现行名单 + 初筛评分 + 22 年滚动窗口 + 退出归因 + 六条结论
    scripts/build_page.py             # 渲染层：生成 本期交付/全市场初筛-三市场与历史窗口.html
    scripts/run.py                    # 入口：每年 5 月后到期才联网抓取，否则只重算渲染（--offline / --refresh）
    data/                             # 紧凑快照：a_annual / a_interim / a_q3_2026 / hk_annual .json.gz、a_price、a_hist_px、live_us、funnel、meta
    output/screening.json             # 计算结果（三市场名单 + 评分 + 滚动窗口 + 归因 + 结论）
  card_system/
    build_cards.py                    # 卡片/偏好分/FCF/risk 派生生成器（手写源文件）
    template.html                     # 首页模板（手写源文件；含全部 CSS/JS 与 riskHtml 等渲染函数）
  research-system/
    config/
      market_review_rules.json        # 价格层 KDJ-J 规则 v2.0.0（手写源文件）
      dividend_review_rules.json      # 高股息规则 v1.2.0（手写源文件；改阈值须升版本）
      review_rules.json               # 季报三色与年度/圈选规则 v1.0.0（v2.6.4 补入公开仓）
      periods.json                    # 当前季度期次（如 2026Q3）
    data/
      evidence.jsonl                  # 冻结证据台账 10 条 verified=0（严禁改）
      scan_flags.csv                  # 估值提醒输入快照（供高股息 r_req 对照）
    scripts/                          # market_review / dsm_daily / dividend_review / build_*_page 等（公开仓子集）
    src/                              # periods.py / quarterly_data.py
    output/
      A股研究总单-2026版-2026-12-26.csv  # 178 家名单主表（卡片 roster 来源）
      company_card_facts.json         # 卡片事实/核心指标/德业 dossier 快照
      research_queue.json             # 任务队列计数（total=146, combined_total=205）
      daily_status.json               # 最近一次价格层拉取状态（as_of、matched 等）
      periodic_review/                # 季报三色快照（季报复核-2026Q3.json、review_ledger.json）与年度快照目录
      market_review/                  # 价格层复核产物与 ledger/base_bars
      dividend_review/                # 高股息四件套（json/csv/md/html）
      docs/ 实际位于 pipeline/research-system/docs/  # 高股息 v1.1 / v1.2 差异清单
data/
  company_cards.json                  # 178 卡数据（自动生成）
  price_history/                      # 每日价格层 JSON 归档（目前仅保留最新一份）
tests/
  test_dsm_pipeline.py                # test_01 ~ test_15（CI 离线 unittest 入口）
  test_screening.py                   # 全市场初筛 7 项（计数自洽 / 评分有界 / 窗口连续 / 行过门槛 / 归因事件 / A 股无 ST 重复 / 页面已渲染）
本期交付/                             # 页面入口与季度/年度快照产物；会整目录部署到 Pages
  高股息介入观察-2026-12-26.html       # 高股息在线页（入口文件名来自规则 config outputs）
  价格层定期复核-2026-12-25.html 等    # 价格层 / 估值提醒 2.2 / 季度变化 / 季报复核 / 年度复核 / P1 深研卡
  第三方审计说明书-china-quality-equity-research-v2.1.1.md # 【历史底稿】对应 tag v2.1.1，路径不适用于当前 main
  项目全链路审计总结-2026-12-24.md      # 【历史底稿】对应 12-24 本地 research-system V2 早期结构
  AI协作与交接记录.html                 # AI_HANDOFF 的手机可读在线版（build_html.py 生成，随每日流水线刷新）
AI_HANDOFF/                           # 本目录：多 AI / 多设备交接记录（手写 Markdown + registry.json + build_html.py）
index.html                            # 首页「公司卡片目录」（自动生成，930KB 自包含单文件）
README.md / CHANGELOG.md              # 面向用户/使用者的说明与版本变更（AI 过程记录放 AI_HANDOFF/，不要混写）
```

## 4. 哪些不要手改、哪些可以改

- **不要手改（由脚本生成，下次流水线会覆盖或导致口径漂移）**：`index.html`、`data/company_cards.json`、`本期交付/全市场初筛-三市场与历史窗口.html` 与 `pipeline/screening/output/`、`pipeline/screening/data/`（改口径改 `pipeline/screening/config/rules.json` / `screen.py`，再跑 `python pipeline/screening/scripts/run.py --offline`）、`data/price_history/*.json`、`pipeline/research-system/output/daily_status.json`、`pipeline/research-system/output/market_review/*`（除理解后修改生成器）、`pipeline/research-system/output/dividend_review/*`、`本期交付/价格层*`、`本期交付/高股息介入*`、`本期交付/AI协作与交接记录.html`。
- **改了要立刻重生成产物**：改 `template.html` / `build_cards.py` 后 → 跑 `python pipeline/run_daily.py`（在线模式，CI 里也是这么跑；本地没 `_dsm_cache` 时 `--offline` 会因缺 CSV 报错）或推到 GitHub 触发 `daily-delivery.yml`。改 `AI_HANDOFF/*.md` 后 → 跑 `python AI_HANDOFF/build_html.py`。
- **手写源文件（放心改，但按规则升版本/写记录）**：`config/*.json`（规则，注意版本纪律）、`scripts/*.py`、`build_cards.py`、`template.html`、`tests/test_dsm_pipeline.py`、`README.md`、`CHANGELOG.md`、`AI_HANDOFF/*.md`（除自动生成的 HTML）。

## 5. 新 AI 最容易误读的 8 个事实（已逐条在 2026-12-27 核实）

1. **v1.0.0 → v1.1.0 → v1.2.0 高股息分布为什么有三个数字**：v1.0.0 是 `A1 / B1 44 / B2 90 / C 13 / D 30`（v2.5.0 CHANGELOG 记的就是这个）；v1.1.0 因 301128 强瑞技术 D→B2 far（OCF 覆盖 0.58→0.65）变成 `A1 / B1 44 / B2 91 / C 13 / D 29`；v1.2.0 红旗层才是现在的 `A0 / B1 23 / B2 113 / C 13 / D 29`。三组数字都没写错，只是对应版本不同。
2. **产物文件名里的日期不等于交易日**：高股息产物固定叫 `高股息介入复核-2026-12-26.*` / `高股息介入观察-2026-12-26.html`（来自 `rules["outputs"]` 配置名），但里面主锚价格快照日期是 `2026-12-25`（上一交易日），README 写「2026-12-26 快照」指的是计算快照生成日口径。判断数据新旧看 JSON 内的 `snapshot` / `as_of` 字段，别看文件名猜。
3. **178 vs 205 vs 448 vs 105**：
   - 178 = 当前公司卡片名单（公开仓 roster）；
   - 205 = 研究任务卡数（146 初筛 + 59 P1），见 `research_queue.json`；
   - 448 = DSM `income.csv` / `balance.csv` 抓取代码数（含扩展池），观企只映射其中 178 家；
   - 105 = 估值提醒名单（105 家，`r_req%` 对照用，高股息里只有 105 家可比 `implied_spread_pp`）。另 DSM 财务测试 69 项 / 本地私有 pytest 105 项也与家数无关。
4. **金融 10 家不是用 `income.csv` 的 `template` 列判断的**：`attach_income_risk` 里 `is_fin` 取 `balance.is_fin`（balance 模板 B/I/S），因此会出现 600036 `income.template="G"` 但 `income.is_fin=true` 的正常现象（利润表行来自 G 模板接口或合并缓存，但金融属性按资产负债/现金流口径判定）。
5. **利息费用显示 0.0 亿但利息保障有值**：`interest_fy` 按亿元四舍五入保留 2 位，原始利息小于 50 万元（0.005 亿）时显示 `0.0`（如 300628、603868、920138），但 `interest_cover` 用未舍入原值计算。`interest_fy` 为负（如 601138 工业富联 -33.36 亿，利息收入大于支出）时利息保障记 None。
6. **52 周高低是「盘中最高/最低价」不是收盘价**：DSM `drawdown_52w` 取日线尾 250 根 `high_max` / `low_min`（窗口上限 250、不足 60 根返回 None），`距52周高%` = `(最新 close ÷ high_max − 1)×100 ≤ 0`。预演抓 800 根只是为了保证上市够久的股票窗口充足。
7. **Pages 站点文件树 ≠ GitHub 仓库文件树**：`daily-delivery.yml` 只把 `index.html`、`本期交付/`、`data/company_cards.json` 拷进 `_site` 发布。因此 `https://logic77lhl.github.io/.../AI_HANDOFF/xxx.md` 会是 **404**（属于正常设计），要看在线 Markdown 渲染页请去 `本期交付/AI协作与交接记录.html`，或在 `github.com` 仓库页面看 `AI_HANDOFF/`。
8. **本目录提交 author 都是 `Hailong`**：历史 git 提交（除 `github-actions[bot]`）Git 署名统一是 `Hailong <logic77lhl@users.noreply.github.com>`，这是 git 配置身份，**不代表每次是用户本人手敲**——大部分由本机 WorkBuddy 会话代提交，另有 1 次记录在案的「另一 AI」并行工作（见 `entries/` 中 2026-12-24 盛弘股份条目）。
