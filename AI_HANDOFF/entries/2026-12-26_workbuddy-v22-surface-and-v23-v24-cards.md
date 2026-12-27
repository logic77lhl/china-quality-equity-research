# 公开仓工作树替换为观企季度交付面（v2.2）→ Pages 自包含流水线（v2.3.0）→ 公司卡片目录（v2.4.0）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261226-v22-guanqi-cards` |
| 起止时间 | 2026-12-26 19:33 ～ 21:47（北京时间，由 git UTC 提交时间 +8h 换算） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | 未逐笔记录 / unknown |
| 设备标签 / 环境 | 原工作机 PC-Windows |
| 证据依据 | 远端 commits `544da2c1`、`2beff882`、`c17a528f`、`8ba29a5b`、`da62316f` 等、CHANGELOG v2.2/v2.3.0/v2.4.0、memory |
| 涉及仓库 | `logic77lhl/china-quality-equity-research`（Public）、`logic77lhl/daily-stock-metrics`（Public，DSM 观察池扩充） |
| 任务状态 | 已完成并上线 |

## 1. 用户原始意图与指令要点
- 收敛交付面：不要多页拼盘和 Markdown 混排，手机打开要能直接看懂和操作；按季度一次性更新；后来进一步收敛为「公司卡片目录」单页。
- 数据每天自动更新，但不能让本地没开机导致线上不更新 → 采用 DSM 云端采集后推送模式。

## 2. 关键版本与提交
- **v2.2（commit `544da2c1`）**「replace repo with Guanqi quarterly delivery surface」：
  - 公开仓 `main` 工作树从 v2.1.1 雷达多目录结构替换为「一个入口页 + 一页 README + 本期交付/」；旧版保留在 **tag `v2.1.1`（`f95f65a`）** 与 git 历史。
  - 纳入财报三色 + 价格层 KDJ-J 极简版 + 估值提醒 2.2 + 研究队列（205 张卡口径）+ 本季变化与待办；季度更新由 `config/periods.json` 驱动；待办勾选只写 `localStorage`。
- **v2.3.0（commit `2beff882`）**：
  - 开启 GitHub Pages（workflow 部署），`daily-delivery.yml` 当时有多档 schedule 兜底 + 手动触发 + 幂等防重 + deploy-pages 三次重试。
  - 价格源切到 DSM：178 家全部进入 DSM 观察池（`curated: true` 永不淘汰），补齐缺失的 65 家进 `2026-12-25` 归档；北交所 920 段在 DSM 增加 `bj` 映射并用**新浪日 K** 兜底（已在 GitHub Actions 云端实测通过——本机与 CI 出口 IP 被数据源限流表现不同，北交所映射必须在云端实测）。
  - 新建公开仓自包含 `pipeline/`（纯 Python 标准库，零 pip 依赖）与 `pipeline/run_daily.py`；新增数据新鲜度横幅（异常挂琥珀色警告）、「较上一交易日 J 信号变化」Top 5 待办。
- **v2.4.0（commit `c17a528f`）**：
  - 首页改为现在的 178 家公司卡片目录（搜索/筛选/排序 + 弹窗卡片），去掉 `.md` 直链与 Markdown 混排（这一约定后来写进 `test_04`）。
  - **改推送模式**：DSM 侧在 `daily.yml` 写好 `DONE` 与缓存后直接 `workflow_dispatch` 观企 `daily-delivery.yml`（传 `inputs[as_of]`、`dsm_run_id`、`dsm_sha`），撤掉观企自己的 4 档 cron 轮询。
  - 从 DSM `_fin_cache/fundamentals.csv`、`dividends.csv` 汇总真实 5/10 年财报与分红序列；德业股份附完整深研档案摘要（草稿，`dossier`）。
  - 修复远端 CSV 拉取缓存坑（commits `8ba29a5b` / `da62316f`）：`raw.githubusercontent.com` CDN 实测会缓存旧版 `dividends.csv`（曾比线上少 23 行），`dsm_csv` 改为优先走 GitHub **Contents API**（`Accept: application/vnd.github.raw+json`），raw 仅作回退，且只在本地缓存不存在时拉取。

## 3. 测试与验证
- `pipeline/` 与 `tests/test_dsm_pipeline.py` 自包含进公开仓，CI 在 `Run daily pipeline` 之后跑 `python -m unittest discover -s tests -v`（保证测试测的是本次重新生成的 `index.html`）。

## 4. 踩坑记录（给后来的 AI）
- `run_daily.py` 每次会重写 `index.html`、`data/company_cards.json`、`本期交付` 若干文件与 `daily_status.json`；改动模板后必须走流水线重生成，不能只改生成后的 HTML。
- 定时 workflow 的 cron 在高负载 GitHub 上会延迟数小时，所以后来改为「外部定时服务打 DSM → DSM dispatch 观企」的事件链，而不是两个仓库各自 cron 去猜对方跑完没有。
