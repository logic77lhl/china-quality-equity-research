# 全市场初筛做成可复现年度模块 + 结论区（v2.9.0）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20270102-screening-module-v290` |
| 起止时间 | 2027-01-02 19:09 ～ 2027-01-02 19:30（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy |
| 模型（`model`） | GLM-5.3-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | PC-Windows-WorkBuddy / Windows 11 + Python 3.13 + `gh` CLI（Git Data API 推送） |
| 证据依据（`evidence_basis`） | 本次会话亲自操作：写 `pipeline/screening/` 四个脚本 + 压缩快照、实跑全量重算 10s、unittest 22 项、本地推送（gh api）、CI run 53290223279、线上带 `?t=` 验收 |
| 涉及仓库 | china-quality-equity-research（Public） |
| 任务状态 | 已完成并上线 |
| 关联前序记录 | `20270102-rolling-window-v282`、`20270102-screening-rework-v281`、`20270102-all-market-screening-v280` |

## 1. 用户原始意图与指令要点
- 用户原话：「**这些都还是停留在工具层面上，那我们要结论呀，对不对？我们要做完之后把它变成可以复现的，对不对？每年可以更新的，然后提供给我，而不是说做完就做完了，做完之后我们还要精炼，然后提供给一个比较好的视角去看，对不对？**」
- 拆成四件事：①要**结论**（不是脚本、不是方法论）；②要**可复现**（数据、口径、计算、渲染都在仓库里，谁都能重跑）；③要**每年自动更新**（年报出完就刷，不是一次性）；④要**精炼**（好视角，一眼能读）。
- 沿用红线：不改卡片数据 / 证据台账 / 偏好分 / J 信号 / 高股息规则；不加目标价与买卖建议。

## 2. 动手前发现的问题
- v2.8.x 的初筛（`_screen_roll.py` / `_screen_v2.py` / `_build_page2.py`）全是**本机一次性脚本**：数据在 `_screen_cache/`（108MB，不入仓）、口径写死在脚本、页面是手写 HTML 串——换台机器就复现不出来，更不会每年自己更新。
- 页面只有「名单 + 历史表」，**没有结论**：读完 22 年逐年表，读者要自己总结规律。
- 历史窗口只有「谁在榜」，没有「**为什么出榜**」——这是最有信息量的一个视角，之前缺失。
- 复核发现一处口径不一致：A 股金融的「股息率 ≥2%」用的是东财 `ZXGXL`（只含年终分红），而页面其它列（股息率 / 分红率）已合并中期分红 → 农行、邮储、南京、苏州、厦门银行、瑞达期货 6 家被误杀。

## 3. 具体怎么做的
### 3.1 模块结构 `pipeline/screening/`（约 5.9MB）
- `config/rules.json`：三市场的门槛（非金融 8 条 / 金融 6 条 / 港股附加 5 条）、初筛评分权重（40/25/15/10/10）、滚动窗口定义、年度刷新规则；代码只读配置不写死数字。
- `data/` 紧凑快照：`a_annual.json.gz`（2000–2025 年度 8 字段，原始 55MB → 4.4MB）、`a_interim.json.gz`（2021–2025 中期分红）、`a_q3_2026.json.gz`（季报归母同比）、`a_price.json`（现价 5,628 条）、`a_hist_px.json`（22 年窗口年末价 1,546 条）、`hk_annual.json.gz`（5 年年度指标）、`live_us.json`（美股名单快照）、`funnel.json`、`hk_anchor2019.csv`、`meta.json`。
- `scripts/screen.py`：**确定性重算**（不联网，约 10 秒）——A 股现行名单（从年度 + 中期 + 季报 + 现价现场算）、港股现行名单（从 5 年年度现场算）、22 年滚动窗口、退出归因、六条结论 → `output/screening.json`。
- `scripts/build_page.py`：渲染 `本期交付/全市场初筛-三市场与历史窗口.html`（只用 `output/screening.json`，不重算）。
- `scripts/fetch.py`：抓取层（东财公开接口年报 / 中期 / 季报 + 新浪现价 + 腾讯不复权 K 线；港股同接口），按年增量写快照。
- `scripts/run.py`：入口。每年 5 月后、`latest_annual_year < 今年-1` 才联网抓取，其余只重算渲染；`--offline` / `--refresh` 可强制。
### 3.2 每年自动更新
- `daily-delivery.yml` 每日调 `run.py` 并 `git add pipeline/screening`（平常只重算，秒级；到期自动抓一次）。
- 新增 `.github/workflows/screening-refresh.yml`：每年 5 月 1 日 10:00（年报披露完）+ 手动 → `run.py --refresh`（A + 港股）→ unittest → 提交 → 触发 daily-delivery 重新部署 Pages。
- `run_daily.py` 在 build_cards 之后调 `run.py`，失败只告警不阻塞。
### 3.3 页面「结论先行」（六条 + 归因表 + 在榜年数分布）
1. **门槛极严，稀缺的是「同时便宜」**：6,701 家样本 → 149 家（A 77 / HK 35 / US 48，去重后）；A 股 5,226 家 77 家 = 1.5%；ROE 关砍掉 93%。
2. **通过不是永久标签**：22 榜 243 家上过榜，每年中位数 20 家；5 年留存 34%；151/243（62%）只在一两年出现；满 10 年只有 7 家。
3. **出榜一半是赚少了，三分之一是贵了**：207 次退出主因——ROE 下滑 108（52%）、估值变贵 72（35%）、现金流转弱 11（5%）、分红率下降 11（5%）、分红中断 5（2%）。
4. **能在榜上待久的，几乎只有一种公司**：连续最久 16 年（中国银行、工商银行）；≥7 年 11 段金融占 8 段；≥10 年非金融只有海澜之家（2016–2025）。
5. **榜单是周期出现的，不是稳定存在的**：2007 空榜（16 家过质量关，PE 最低 22.1）、2008 新进 12 家、近三年 87–92 家。
6. **今天的名单八成来自老面孔**：现行 A 股 77 家中 64 家（83%）曾在 22 年滚动榜出现，仅 13 家首次上榜。
- 新增「为什么出榜」表（6 类主因 + 次数 + 占比）与「在榜年数分布」（1 年 105 / 2 年 46 / 3–5 年 66 / 6–9 年 19 / 10 年+ 7）。
### 3.4 复核修正（口径不一致）
- A 股金融「股息率 ≥2%」改用「年度 + 中期合并后的股息率」（与页面其它列同口径）。修正后 A 股金融 16 → 22 家（新增 601288 农业银行、601658 邮储银行、601009 南京银行、002966 苏州银行、601187 厦门银行、002961 瑞达期货），A 股 71 → 77，去重 143 → 149；漏斗 A 金融列股息率关 17 → 24、季报关 16 → 22。A 非金融 55、港股 35、美股 48、滚动 22 榜 243 家与归因数字不变。

## 4. 改了哪些文件（仓库路径）
- 业务提交 `4e47bf303d`：
  - `pipeline/screening/`：`config/rules.json`、`data/` 13 个快照、`scripts/{screen,build_page,fetch,run}.py`、`output/screening.json`（新增 17 个文件）
  - `本期交付/全市场初筛-三市场与历史窗口.html`（重生成，156,523 字符，新增结论区 / 归因表 / 在榜分布）
  - `pipeline/run_daily.py`（接入 run.py）、`.github/workflows/daily-delivery.yml`（git add pipeline/screening）、`.github/workflows/screening-refresh.yml`（新增）
  - `tests/test_screening.py`（新增 7 项）
  - `pipeline/card_system/template.html` 与 `index.html`（入口文案「A 股 77 … 六条结论」）
  - `CHANGELOG.md`（v2.9.0）
- handoff 提交：本 entry、`AI_HANDOFF/registry.json`、`AI_HANDOFF/HANDOFF_LOG.md`、`AI_HANDOFF/CURRENT_STATE.md`、`AI_HANDOFF/REPO_MAP.md`、`本期交付/AI协作与交接记录.html`（`python AI_HANDOFF/build_html.py` 重建）。

## 5. 测试与验证
- 本地 `python -m unittest discover -s tests` → **22 项 OK**（原 15 + 新增 `test_screening.py` 7 项：计数自洽 / 评分有界 / 窗口连续 / 历史行过门槛 / 归因事件数 / A 股无重复与 ST / 页面已渲染）。
- 确定性：`python pipeline/screening/scripts/run.py --offline` 从快照重算 + 渲染全链路 10 秒，重复跑结果一致（`output/screening.json` 逐字节相同）。
- 页面结构：标签配平（table 8 / tr 462 / td 4422 / div 49 / details 4）；无 `None`；关键区块「⓪ 结论 / ① 名单 / ② 漏斗 / ③ 滚动窗口 / ④ 口径与边界 / 为什么出榜 / 在榜年数分布」各 1–2 处。
- 红线：未动 `data/company_cards.json`、证据台账、偏好分、J 信号、高股息规则；无目标价与买卖建议。

## 6. 提交、工作流与线上验收
- 业务 commit：`4e47bf303d679d1659d4ef8affdb333b94a0afa7`（父 `6a6ee1531f`，v2.8.2 handoff 后）。
- 触发 `gh workflow run daily-delivery.yml` → run **53290223279**（success，head `4e47bf303d`）；CI 随后提交 `1448db4091`（`daily delivery 2027-01-02 price as_of=2026-12-31`，重生成 index 仍保留新入口文案）。
- 线上验收（带 `?t=`）：`本期交付/全市场初筛-三市场与历史窗口.html` 200、156,524 字符；「⓪ 结论：跑完 22 年 / A 股 77 / 港股 35 / 美股 48 / 149 / 243 家上过榜 / 为什么出榜 / 在榜年数分布 / 出榜一半是赚少了 / pipeline/screening/scripts/run.py / 每年 5 月年报出齐后自动更新」全部命中；`index.html` 200 且含「A 股 77 · 港股 35 · 美股 48」「六条结论」。
- handoff commit：见 `git log` 中 `docs(handoff): 2027-01-02 全市场初筛模块化与结论区（v2.9.0）登记` 一笔。

## 7. 遗留问题、风险与下一步
- 美股仍是快照（`live_us.json`），不随年度自动抓取——美股 6 个数据集体量大、且东财美股金融指标缺失；`rules.json` 的 `refresh.markets_auto` 只写 A（港股在 refresh 流程里一起抓），美股更新需另行手工。
- 港股滚动历史仍只有 2019 单年锚点，未做 5 年滚动窗口（数据只入仓了 2021–2025 五年）。
- `fetch.py` 的年度刷新链路本轮未在真网络下完整实跑（只在本机验证了取数函数与逻辑），由 `screening-refresh.yml` 在 2027-05-01 首跑，需观察一次。
- 结论第 3 条的归因主因是「首个命中」归并（数据缺失 > 盈利 > 现金流 > 分红中断 > 分红率 > 估值），同一年可能多因并存；`by_any` 已存但页面只展示主因。
- 回滚：`revert 4e47bf303d` 即回 v2.8.2（页面无结论区、脚本回本地一次性）。
