# 观企 · 公司卡片目录

> **在线工作台（手机/电脑浏览器直接打开）：** https://logic77lhl.github.io/china-quality-equity-research/

一页看清「这个名单一共有哪些公司」，点任意一家打开统一公司卡片：优势与核心指标、近 5/10 年营收与利润、最近季度、分红、护城河/首要验证点、最新季报与 KDJ-J 价格信号。

## 1. 数据怎么来（采集在 DSM，推过来）

- 行情与财务数据均由姊妹仓库 `logic77lhl/daily-stock-metrics`（DSM）按外部心跳每交易日 16:35 采集：
  - `metrics_{date}.csv`：178 家日/周/月 KDJ-J、收盘价与估值；
  - `_fin_cache/fundamentals.csv` / `dividends.csv`：季报/年报（营收、归母、ROE、毛利率、净现比）与每股分红历史；
  - 北交所 920 段由 DSM 用新浪日 K 兜底。
- **DSM 写完 `DONE` 并推送后，直接 `workflow_dispatch` 推本仓库的 `daily-delivery.yml`**，附上采集日期与运行 ID；本仓不再轮询 DSM，只保留手动刷新入口：[Actions → daily-delivery → Run workflow](https://github.com/logic77lhl/china-quality-equity-research/actions/workflows/daily-delivery.yml)。
- 本仓 `pipeline/`（纯 Python 标准库、零 pip 依赖）重建：`data/company_cards.json` + 首页 `index.html` + 价格层/变化页，再发布 GitHub Pages。同一份数据幂等跳过空提交；拉取失败保留上一版并在页面标警告。

## 2. 页面怎么用

1. **搜索 / 筛选**：输入公司名、代码或行业；按核心/季报红/5 年 ROE≥20%/分红率≥50%/有完整十年财报筛选，也可点列头排序。
2. **点公司看卡片**：核心指标（5 年 ROE 最低/均值、ROIC、净现比、毛利率、分红率、PE 分位）→ 近 5/10 年营收与归母图/表 → 最近 8 季度 → 分红明细 → 首要验证点与护城河待验证问题。德业股份附完整深研档案摘要（草稿）。
3. **两层并列**：财报层季报三色（季度更新，`review_rules.json` v1.0.0）与价格层 KDJ-J（每日更新，`market_review_rules.json` v2.0.0，月线/周线红黄绿已撤）并列，不叠加为单一分数。

## 3. 边界与红线

- `J 超卖 ≠ 买点`；下跌趋势中 J 可钝化。不输出买卖建议、目标价，不自动修改研究结论与证据台账。
- 146 张初筛任务卡 + 59 张 P1 = 205 张；证据台账 10 条、`verified=0`、无人工签认台账。
- 除德业草稿外，其余公司卡片展示「首要验证点 / C 维护城河待验证问题」，不臆造护城河结论；研究状态保持「未研究」。
- 估值提醒 2.2、研究队列工作台、P1 深研卡为季度快照产物，保留在 `本期交付/`。

## 4. 目录

- `index.html`：唯一入口「公司卡片目录」（自包含 HTML，无 Markdown 混排）
- `data/company_cards.json`：178 家公司结构化卡片数据
- `本期交付/`：价格层看板、估值提醒 2.2、季度变化与待办、研究队列工作台、P1 深研卡
- `pipeline/`：自包含每日刷新产线（`python pipeline/run_daily.py`）；`pipeline/card_system/` 公司卡片生成器
- `tests/`：离线单测、链接与红线检查
- `data/price_history/`：每日价格层 JSON 归档

旧版研究雷达 v2.1.1 通过 Git tag `v2.1.1` 与历史保留可查。
