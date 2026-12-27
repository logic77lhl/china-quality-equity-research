# 卡片新增独立「技术面」标签页（v2.6.10）：近一年日 K 线 + 价格信号

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261228-technical-tab` |
| 起止时间 | 2026-12-28 06:53 ～ 07:25（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | Kimi-K3.2-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | 原工作机 `PC-Windows-WorkBuddy` / Windows + 托管 Python 3.13 + Node 22 + Chrome headless 视觉检查 |
| 证据依据 | 用户手机截图（吉比特 603444「钱与风险」页）与原话「卡片这了单独来个 技术面的呢」；全量日 K 抓取与 12 项契约测试、桌面/390px 手机截图 |
| 涉及仓库 | `logic77lhl/china-quality-equity-research`（Public，数据、页面与交接记录） |
| 任务状态 | 已完成并上线（本地 12 项 OK；提交/CI/线上验收见第 6 节） |
| 关联前序记录 | `20261228-fundamentals-onepager`、`20261227-business-mix` |

## 1. 用户原始意图与指令要点

用户发来手机端卡片截图（吉比特 603444 打开「钱与风险」标签页），要求「**卡片这了单独来个 技术面的呢**」——即技术面/价格走势不与「钱与风险」混在一起，单独成页。承接此前「是股价的 K 图吗」一问，这次明确要 K 线落到卡片里。

## 2. 动手前发现 / 问题诊断

- 上一轮实测腾讯 `web.ifzq.gtimg.cn/appstock/app/fqkline/get` 前复权日 K 可用（与 DSM 计算 KDJ-J 同口径），但当时按「基本面优先」未落地。
- 逐家验证：174 家 A 股（沪/深主板、创业板、科创板）腾讯 `qfqday` 均有 250 根；4 家北交所（920138/920599/920029/920982）腾讯仅 1 根历史，回退新浪 `CN_MarketData.getKLineData` 得到 92 / 250 / 250 / 250 根（**不复权**，页面逐卡标注）。
- 所有 K 线最后一根日期均为 `261225`（2026-12-25），与卡片价格 `price_as_of` 一致。

## 3. 具体怎么做的（方法、参数、口径）

- 新增 `pipeline/card_system/fetch_price_kline.py`（纯标准库、6 线程、3 次重试，仅手工刷新运行，CI 不联网抓）：产出 `data/price_kline.json`（**1,841,572 bytes**），每根 `[YYMMDD, open, close, high, low, volume]`，覆盖 178/178（腾讯前复权 174、新浪不复权 4），最少 92 根、最多 250 根。
- `pipeline/card_system/build_cards.py`：读取 `data/price_kline.json` 替换模板 `__KLINE_JSON__`，缺失降级 `{}` 不阻塞 CI。
- `pipeline/card_system/template.html`：
  - 新增第 3 个标签页 **「技术面」**（一眼看懂 / 靠什么赚钱 / 技术面 / 钱与风险 / 过去 5/10 年财报与分红 / 要验证的事）。
  - `klineSvg(bars)` 自绘 SVG 蜡烛图：上方日 K、下方成交量，默认「近 3 月（60 根）」，可切「近 1 年（250 根）」；价格轴与日期轴自适应，**A 股习惯红涨绿跌**（`#b42318` 涨 / `#177245` 跌）。
  - `techHtml(c)` 还展示当前价格信号、收盘价、距一年高点、日/周/月 J、信号变化，并折叠「口径与边界」：数据源与复权方式、KDJ(9,3,3) 与 min_bars=120、红涨绿跌与季报三色分开看、偏低/新低 ≠ 买点、不输出买卖建议/目标价、未进入观企偏好分。
  - 页尾折叠说明补「技术面」一段；`open()` 重置 `kRange=60`，`#mbody` 点击委托支持 `[data-kr]` 切换。
- `tests/test_dsm_pipeline.py` 新增 `test_12_technical_tab_contract`（178 家覆盖、OHLC 关系合法、数据源标注、页面契约串、权重未加 kline）。

## 4. 改了哪些文件（按仓库列全路径）

- `china-quality-equity-research`：
  - `data/price_kline.json`（新增，1,841,572 bytes）
  - `pipeline/card_system/fetch_price_kline.py`（新增）
  - `pipeline/card_system/build_cards.py`、`pipeline/card_system/template.html`
  - `index.html`（重建，2,911,449 bytes；自包含 HTML 含三份内嵌 JSON）
  - `tests/test_dsm_pipeline.py`（+test_12，共 12 项）
  - `AI_HANDOFF/entries/2026-12-28_workbuddy-kimi_technical-tab-v2610.md`、`AI_HANDOFF/registry.json`、`AI_HANDOFF/HANDOFF_LOG.md`、`AI_HANDOFF/CURRENT_STATE.md`、`CHANGELOG.md`、`本期交付/AI协作与交接记录.html`
- 本地临时探针 `_ui_tech*.html` / `_ui_err.html` / `_ui_*.png`：仅视觉检查，未入库。

## 5. 测试与验证（必须写真实结果）

- `python -m unittest discover -s tests -q` → **Ran 12 tests ... OK**。
- Node 22 `new Function()` 解析首页内联脚本 → 通过；Chrome headless 注入 `open('603444')` + 切「技术面」运行时探针 → **OK**（无未定义变量）。
- 视觉检查：1100×1000 桌面（吉比特 603444 近 3 月、杰理科技 920138 近 1 年）与 390px 手机宽度模拟，K 线、成交量、红涨绿跌图例与价格信号卡片均正常；北交所卡片正确显示「新浪日K（不复权）· 共 92 根日线」及「数据不足」信号（与 min_bars=120 门槛一致）。
- 冻结红线未动：规则版本、178 卡、偏好权重 40/25/15/10/10、J 不进分、evidence.jsonl 10 行 `verified=0`、高股息 v1.2.0 均保持原样。

## 6. 提交、工作流与线上验收

- 公开仓提交：`15e4e3998835e7a58a6ac3334b377cad4c532f7a`（12 文件，`4ff50685` → `15e4e399`，message `feat(tech): v2.6.10 ...`）；回填本节的登记提交见 `git log -1`。
- GitHub Actions `daily-delivery.yml`：dispatch run **`52184622327`**（headSha `15e4e399`），**success**，CI 内 12 项测试通过、Pages 部署成功；CI 未产生新提交，远端 main 保持 `15e4e399`（幂等生效）。
- 线上验收：`https://logic77lhl.github.io/china-quality-equity-research/` **200 / 2,911,449 bytes**（含 `id="kline-data"`、`技术面`、`klineSvg`、`techHtml`、`红涨绿跌`、`腾讯前复权日K`、`新浪日K（不复权）`）；`本期交付/AI协作与交接记录.html` **200 / 402,213 bytes**（`const ENTRY_COUNT = 18;`、`data-eid="20261228-technical-tab"`、`显示全部 18 条` 均在）。

## 7. 遗留问题、风险与建议的下一步

- 自包含首页体积由 1.07MB 增至约 2.91MB（内嵌 1.84MB 日 K 数据），手机首次加载需多约 1.8MB；若后续嫌重，可改为外链 `data/price_kline.json` 异步加载，但会失去「单文件自包含」特性。
- 北交所 4 家为新浪**不复权**日 K，且 920138 仅 92 根（上市时间较短）；价格信号按 DSM 规则显示「数据不足」，不强行补算。
- 日 K 为静态快照（截至 2026-12-25），刷新运行 `fetch_price_kline.py` 并 rebuild 首页即可；或在后续把抓取接入 DSM 每日流水线。
- 回滚方法：revert 本次 v2.6.10 提交（或删除 `data/price_kline.json` 后重建首页，模板会降级为空数据）。
