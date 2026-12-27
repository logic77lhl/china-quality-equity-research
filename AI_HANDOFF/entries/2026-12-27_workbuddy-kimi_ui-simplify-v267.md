# 页面减负改版（v2.6.7）：降术语密度、压缩默认说明、重排首页与详情排版

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261227-ui-simplify` |
| 起止时间 | 2026-12-27 13:20 ～ 14:00（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | Kimi-K3.2-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | 原工作机 `PC-Windows-WorkBuddy` / Windows + 托管 Python 3.13 + Node 22 + Chrome headless 视觉检查 |
| 证据依据 | 用户原话反馈 + 本机改版前后可见文案计数、9 项 unittest、JS 语法检查、桌面与 390px 手机宽度截图核对 |
| 涉及仓库 | `logic77lhl/china-quality-equity-research`（Public，页面与交接记录） |
| 任务状态 | 已完成并上线（本地 9 项 OK；提交/CI/线上验收见第 6 节） |
| 关联前序记录 | `20261227-audit-hardening` |

## 1. 用户原始意图与指令要点

用户原话：「存在几个问题 专业术语太多了 页面说明的文字太多了 另外整体的内容和排版还能优化」。

核心要求：降低专业术语密度、减少默认可见说明文字、优化整体内容与排版。**不改业务规则、卡片数据、权重与冻结台账**；测试契约中的口径名仍须可查。

## 2. 动手前发现 / 问题诊断

接手基准：公开仓 `f06bc626`（v2.6.6 登记提交），本地 `_audit_cqer/` 已有一版未推送的减负草稿（首页默认可见文案已由 1,108 字符 / 606 汉字降到 209 / 124，公司详情拆 4 标签页，交接页默认只显示最近 3 条）。

继续逐屏检查发现 5 处仍未达标：
1. 公司详情「一眼看懂」顶部 `c.strength` 直出「5 年加权 ROE / 5 年均 ROIC / 5 年累计净现比」等长串术语；
2. 关键数字 KPI 标签含 ROIC、PE 分位、利润现金含量、总市值/PE；
3. 「钱与风险」卡片副标题首行直接写「原口径名：利息保障 · 减值 · 股份支付 · 52周回撤」，顶部 KPI 写「利息覆盖倍数」「股权激励费用」；
4. 主表「行业 / 层级」列直出内部研究分类码（如 `原B·细分隐形冠军`、`新增·周期资源（T3）`），列头写 `5年ROE` / `PE`，筛选 chip 写 `ROE≥20%`；
5. 手机宽度下顶部四项统计与筛选结果计数溢出裁切；每次打开弹窗都重复一整段合规边界说明。

## 3. 具体怎么做的（方法、参数、口径）

- **首页（`pipeline/card_system/template.html`）**：
  - 顶部 meta 改为「价格 `price_as_of` ｜ 财报 2026Q3」，去掉构建时间戳「版次」；统计第 4 项改「财报齐全」。
  - 列头 `5年ROE` → `5年盈利`（`title="5年ROE"`）、`PE` → `市盈率`、`行业 / 层级` → `行业 / 分类`；新增 `LAYER_MAP` 将 15 种内部层级映射为「核心白马 / 细分冠军 / 稳定高分红 / 周期资源 / 季度红灯」等短标签，原分类保留在 `title`。
  - 筛选 chip `ROE≥20%` → `盈利≥20%`（`title="5年ROE≥20%"`）；排序项 `5 年 ROE 从高到低` → `5 年盈利从高到低`。
  - 长说明仍折叠在页尾 `<details class="help">「颜色怎么读 · 口径与边界（点开）」</details>`；季报与价格标签维持「正常/留意/需核查」「偏低/新低/偏高/中性」。
- **公司详情 4 标签页（一眼看懂 / 钱与风险 / 过去 5/10 年财报与分红 / 要验证的事）**：
  - 顶部改为一句口语短摘要「近 5 年盈利 X% · 毛利率 Y% · 分红率 Z% · 价格信号 中性」，原 `c.strength` + `c.valuation` 全文收进 `<details class="more">完整指标摘要</details>`。
  - KPI 改用「5年盈利 均/低 / 投入回报 / 利润变现金 / 毛利率 / 分红率 / 市值 / 市盈率 / 估值位置 / 距一年高点」，原口径写在 `title` 与展开区。
  - `fcfHtml` 中「自由现金流收益率」→「现金流回报」（明细区保留原口径名 `FCF 与资产负债（年报派生）`）；`riskHtml` 顶部改「还息能力 / 减值合计 / 激励费用 / 距一年高点」，原口径名 `利息保障 · 减值 · 股份支付 · 52周回撤`、`股份支付`、`距52周高%` 全部移到展开明细，保证契约字符串仍在页面内。
  - 弹窗底部边界说明压缩为「只做研究复核，不输出买卖建议、目标价。」；完整边界说明保留在首页折叠区。
- **手机排版**：`@media(max-width:640px)` 调整 `.stats` 四项等宽自适应、`.stat span` 缩字号、`.count` 单独占一行右对齐、`.tab` 收紧内边距；表格保持横向滚动，首列与关键列优先可见。
- **交接页（`AI_HANDOFF/build_html.py`）**：标题「观企 · 谁做过什么」、核心文档短名、默认只显示最近 3 条 entry 并提供「显示全部 15 条」、去渐变顶栏；本次重跑 `build_html.py` 同步第 15 条。
- **顺手修正 v2.6.6 文档错位**：`HANDOFF_LOG.md` 中第 14 条被误放在「历史 AI 参与谱系」表内，已移回「全部条目（倒序）」表顶部。

## 4. 改了哪些文件（按仓库列全路径）

- `china-quality-equity-research`：
  - `pipeline/card_system/template.html`：上述全部 UI、文案、手机 CSS 与短标签映射
  - `index.html`：由 `template.html` + 现有 `data/company_cards.json` + `build_cards.dividend_link_html()` 重建（931,362 bytes）
  - `AI_HANDOFF/build_html.py`：交接页减负版（沿用 v2.6.6 草稿）
  - `本期交付/AI协作与交接记录.html`：重跑 `build_html.py` 生成（`ENTRY_COUNT = 15`）
  - `AI_HANDOFF/entries/2026-12-27_workbuddy-kimi_ui-simplify-v267.md`：本条
  - `AI_HANDOFF/registry.json`、`AI_HANDOFF/HANDOFF_LOG.md`、`AI_HANDOFF/CURRENT_STATE.md`、`CHANGELOG.md`：版本与交接登记
- 本地临时探针 `_ui_*.html` / `_ui_*.png` / `_chrome_err.txt`：仅在工作区根目录做视觉检查，未入库。

## 5. 测试与验证（必须写真实结果，没跑就写没跑）

- `python -m unittest discover -s tests -v` → **Ran 9 tests ... OK**。
- Node 22 `new Function()` 解析 `index.html` 与交接页内联脚本 → 各 1 段，**均通过**。
- Chrome headless 视觉检查：1280×1000 桌面首页、1100×900 详情「一眼看懂」与「钱与风险」弹窗、390px 内容宽度模拟手机首页；确认统计四项不溢出、计数右对齐、弹窗默认无长串术语。
- 冻结红线未改：`evidence.jsonl` 10 行 `verified=0`、无 `evidence_signoff.jsonl`、卡片 178 家、偏好权重 40/25/15/10/10 与 J 不进分、高股息规则 v1.2.0 基线不变；`test_04`/`05`/`07`/`08`/`09` 契约字符串全部保留。

## 6. 提交、工作流与线上验收

- 公开仓业务与交接提交：`ebdfa9bccc6ced07ee31f831dce826d1e2a3c23f`（9 文件，`f06bc626` → `ebdfa9bc`，message `feat(ui): v2.6.7 页面减负改版...`）。
- GitHub Actions `daily-delivery.yml`：dispatch run **`52120520523`**（headSha `ebdfa9bc`），**19s success**，CI 内 9 项测试通过、Pages 部署成功；CI 未产生新提交，远端 main 保持 `ebdfa9bc`（幂等生效）。
- 线上验收：`https://logic77lhl.github.io/china-quality-equity-research/` **200 / 931,360 bytes**（含 `颜色怎么读`、`5年盈利`、`核心白马`、`盈利≥20%`、`LAYER_MAP`）；`本期交付/AI协作与交接记录.html` **200 / 346,073 bytes**（`const ENTRY_COUNT = 15;`、`data-eid="20261227-ui-simplify"`、`显示全部 15 条` 均在）。

## 7. 遗留问题、风险与建议的下一步

- 本轮只改页面呈现与交接留痕，未改任何业务规则或数据；如需继续精简，可进一步折叠「要验证的事」标签页中的研究状态行。
- 换机/换 AI 提醒：本页为公开仓自包含 HTML，不依赖私有仓；私有仓 `output/` 与 PDF 仍只在本机。
- 回滚方法：`revert` 本次 v2.6.7 提交即可恢复 v2.6.6 页面，数据文件未动。
