# 基本面「一眼看懂」改造为一页判断（v2.6.9）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261228-fundamentals-onepager` |
| 起止时间 | 2026-12-28 06:18 ～ 06:50（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | Kimi-K3.2-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | 原工作机 `PC-Windows-WorkBuddy` / Windows + 托管 Python 3.13 + Node 22 + Chrome headless 视觉检查 |
| 证据依据 | 用户原话「总觉得现在还缺点什么 是股价的k图吗」「如果不是k线还有更好的方式吗 基本面」+ 选择「改造一眼看懂为一页判断」；本机真实数据原型、截图与 11 项契约测试 |
| 涉及仓库 | `logic77lhl/china-quality-equity-research`（Public，页面与交接记录） |
| 任务状态 | 已完成并上线（本地 11 项 OK；提交/CI/线上验收见第 6 节） |
| 关联前序记录 | `20261227-business-mix`、`20261227-ui-simplify` |

## 1. 用户原始意图与指令要点

用户先问「总觉得现在还缺点什么 是股价的k图吗」，随后追问「如果不是k线还有更好的方式吗 基本面」，并在选项中确定「**改造「一眼看懂」为一页判断（推荐）**」。

核心判断：K 线给的是价格轨迹、信息密度低；这个系统真正值钱的是 178 家五年财报、分红、FCF、主营构成与首要验证点，但此前散在 5 个标签页和折叠区里，读者要自己拼判断。按用户「术语少、说明短」的持续要求，应把已有数据翻译成**五句看得懂的判断**。

## 2. 动手前发现 / 问题诊断

- 公开卡片原有那张图是「近 5/10 年营收与归母净利」经营图（`svgChart`），不是股价 K 线；价格层只有收盘价、距一年高点、日/周/月 J、价格信号等数字。
- 数据源实测：腾讯 `web.ifzq.gtimg.cn/appstock/app/fqkline/get` 前复权日 K 可用（250 根与「距一年高点」口径对齐），可随时补 K 线；但本轮按用户选择优先做基本面一页判断，不新增抓取。
- 既有数据的分散点：`strength` / `prefHtml` / 8 个 KPI / 季报行 / `verify_point` 分别在「一眼看懂」不同层级；主营构成在「靠什么赚钱」标签页；FCF 与风险在「钱与风险」。

## 3. 具体怎么做的（方法、参数、口径）

`pipeline/card_system/template.html` 新增 `overviewHtml(c,k)` 与 `sparkRoe(ann)`，「一眼看懂」默认只显示 5 行判断（全部由现有数据自动生成，零硬编码公司结论）：

1. **靠什么赚钱**：`data/business_mix.json` 的 2025 年报分产品前 2 项与合计占比；缺则「主营构成暂缺，显示「—」」。
2. **赚钱稳不稳**：5 年盈利均值/最低、首末营收（亿）+ 5 根近 5 年 ROE 迷你柱（SVG，`sparkRoe`）。
3. **回报与质量**：分红率、毛利率、利润变现金、自由现金流及正负、账上净现金及正负；金融 10 家按边界只展示经营现金流并标「（金融业口径）」，不出现 FCF / 净现金。
4. **现在贵不贵**：市盈率、近 5 年分位、价格信号标签 +「（信号 ≠ 买点）」（原先写死「（偏低 ≠ 买点）」在信号为偏高时语义冲突，已修正）。
5. **最该怀疑**：`verify_point` + 季报触发项，琥珀底色，替代原先藏在折叠区的「最该核实的一件事」。

原来的 `prefHtml(c)`（复核分拆解）、8 个 KPI、最新季报与 J 值全部保留在 `<details class="more"><summary>复核分拆解与更多指标</summary>` 内；「靠什么赚钱」「钱与风险」「过去 5/10 年财报与分红」「要验证的事」四个标签页保持不动。`tests/test_dsm_pipeline.py` 新增 `test_11_fundamentals_onepager_contract`。

## 4. 改了哪些文件（按仓库列全路径）

- `china-quality-equity-research`：
  - `pipeline/card_system/template.html`（新增 `overviewHtml`/`sparkRoe`、`.judge*` 样式、精简「一眼看懂」分支、移除 body() 中重复的 kpi/finLine 定义）
  - `index.html`（重建，1,065,299 bytes）
  - `tests/test_dsm_pipeline.py`（+test_11，共 11 项）
  - `AI_HANDOFF/entries/2026-12-28_workbuddy-kimi_fundamentals-onepager-v269.md`、`AI_HANDOFF/registry.json`、`AI_HANDOFF/HANDOFF_LOG.md`、`AI_HANDOFF/CURRENT_STATE.md`、`CHANGELOG.md`、`本期交付/AI协作与交接记录.html`
- 本地临时探针 `_ui_j*.html` / `_ui_err.html` / `_ui_*.png`：仅视觉检查，未入库。

## 5. 测试与验证（必须写真实结果）

- `python -m unittest discover -s tests -q` → **Ran 11 tests ... OK**。
- Node 22 `new Function()` 解析首页内联脚本 → 通过。
- 修复一处运行时错误：重构时 body() 中 `const kpi`/`finLine` 被移除但 `overviewHtml(c,k)` 与「钱与风险」仍引用 `k`/`finLine`，Chrome headless 注入探针报 `ReferenceError: k is not defined`；恢复 `const c=cur, k=c.core, ann=...` 与 `finLine` 后，探针返回 `OK`，弹窗正常。
- 视觉检查：1100×900 桌面（德业股份 605117、招商银行 600036）与 390px 手机宽度模拟；确认金融业不显示 FCF/净现金、趋势条与五句判断排版正常、边界说明保留。
- 冻结红线未动：规则版本、178 卡、偏好权重 40/25/15/10/10、J 不进分、evidence.jsonl 10 行 `verified=0`、高股息 v1.2.0 均保持原样。

## 6. 提交、工作流与线上验收

- 公开仓提交：`c91f143fc01fad68c6f20e7bcddb46a048d74227`（9 文件，`5fa25592` → `c91f143f`，message `feat(overview): v2.6.9 ...`）；回填本节的登记提交见 `git log -1`。
- GitHub Actions `daily-delivery.yml`：dispatch run **`52181547528`**（headSha `c91f143f`），**success**，CI 内 11 项测试通过、Pages 部署成功；流水线提交 `06e4b8e0`（`daily delivery 2026-12-28 price as_of=2026-12-25`，仅刷新 `本期交付/季度变化-2026Q3.{html,md}`）。
- 线上验收：`https://logic77lhl.github.io/china-quality-equity-research/` **200 / 1,065,299 bytes**（含 `overviewHtml`、`sparkRoe`、`靠什么赚钱`、`赚钱稳不稳`、`回报与质量`、`现在贵不贵`、`最该怀疑`、`复核分拆解与更多指标`、`信号 ≠ 买点`）；`本期交付/AI协作与交接记录.html` **200 / 383,517 bytes**（`const ENTRY_COUNT = 17;`、`data-eid="20261228-fundamentals-onepager"`、`显示全部 17 条` 均在）。

## 7. 遗留问题、风险与建议的下一步

- 本轮只改呈现，五句判断全部由既有数据机械生成，未新增人工结论、未写入证据台账。
- 后续可选：① 同行业横向位置（ROE / PE / 分红率在同行中的排位）；② 近一年前复权 K 线图（腾讯接口已实测可用，作为独立标签页）；③ 主营构成同比变化。按用户优先级推进，不预设一定做。
- 回滚方法：revert 本次 v2.6.9 提交即可回到 v2.6.8 的「一眼看懂」版本。
