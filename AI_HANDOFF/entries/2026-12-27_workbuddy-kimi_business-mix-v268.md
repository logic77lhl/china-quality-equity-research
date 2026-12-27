# 接入主营业务与营收构成（v2.6.8）：178 家 2025 年报分产品占比

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261227-business-mix` |
| 起止时间 | 2026-12-27 22:13 ～ 22:45（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | Kimi-K3.2-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | 原工作机 `PC-Windows-WorkBuddy` / Windows + 托管 Python 3.13 + Node 22 + Chrome headless 视觉检查 |
| 证据依据 | 用户原话追问「主营业务是什么、1234 分别是什么、占比呢」；本机接口实测、全量抓取与 10 项契约测试、桌面/手机截图核对 |
| 涉及仓库 | `logic77lhl/china-quality-equity-research`（Public，数据、页面与交接记录） |
| 任务状态 | 已完成并上线（本地 10 项 OK；提交/CI/线上验收见第 6 节） |
| 关联前序记录 | `20261227-ui-simplify` |

## 1. 用户原始意图与指令要点

用户原话：「公司的业务呢 主营业务是什么 营收的主要来源呢 主营业务是什么 1234分别是什么呢 占别呢」（「占别」即「占比」）。

经确认两项选择：**全 178 家接入卡片** + **以 2025 年报为主口径**。冻结红线不变：不改业务规则、178 卡数量、偏好权重、证据台账 10 行 `verified=0`。

## 2. 动手前发现 / 问题诊断

- 公开 `data/company_cards.json` 卡片字段里只有 `industry`（行业）、`layer`（内部研究分类）、`strength`、`verify_point` 与 5/10 年总营收，**没有主营业务与分产品营收占比**。
- 私有研究仓中「分产品」字样出现 877 个文件，但绝大多数是 A–H 任务卡的待验证问题（「需查 2025 年报分行业/分产品收入表」），仅 300693 盛弘股份、300750 宁德时代、605117 德业股份等极少数人工签认台含零散摘录，不可当作 178 家统一口径。
- 实测东方财富 F10 公开接口 `RPT_F10_FN_MAINOP` 可用：按 `SECUCODE` + `REPORT_DATE='2025-12-31'` 返回 `MAINOP_TYPE`（1=分行业、2=分产品、3=分地区）、`ITEM_NAME`、`MAIN_BUSINESS_INCOME`、`MBI_RATIO`、`GROSS_RPOFIT_RATIO`，A 股 60/68→SH、00/30→SZ、92→BJ 均可查。

## 3. 具体怎么做的（方法、参数、口径）

- 新增 `pipeline/card_system/fetch_business_mix.py`（纯标准库，仅手工刷新时运行，CI 不联网抓此接口）：
  - 遍历 178 个代码，6 线程、每请求 3 次重试；默认 `2025-12-31`，缺失回退 `2024-12-31` 并在卡内标注实际报告期（本次 178/178 均为 2025 年报）。
  - 剔除 `ITEM_NAME` 含「其中」的子项与含「抵减/抵销/抵消」的公司内部抵减行（例：000895 双汇发展「公司内部行业抵减」-9.39%）；按 `MBI_RATIO` 降序留前 4 项；金额 ÷1e8 转亿元，占比/毛利率 ×100 保留 2 位。
  - 产出 `data/business_mix.json`（127,719 bytes）：覆盖 178 分产品、156 分行业、167 分地区；`schema_version=1.0`，含来源、报告期、覆盖统计与边界说明。
- `pipeline/card_system/build_cards.py`：读取 `data/business_mix.json` 并替换模板 `__MIX_JSON__`；数据文件缺失时降级为 `{}` 不阻塞 CI。
- `pipeline/card_system/template.html`：
  - 新增第 2 个标签页「靠什么赚钱」，展示一句话短摘要 + 前 4 大业务占比条（占比、收入亿元、毛利率），折叠区含分行业/分地区与「口径与边界」。
  - 「一眼看懂」顶部短摘要下补一行「营收主力：{第一大业务} {占比}%」，不点标签也能一眼看到核心营收来源。
  - 页尾折叠说明补主营构成口径：个别公司原表分类重叠、前 4 项占比之和可能超过 100%，以年报原文为准；缺失显示「—」，未进入观企偏好分。
  - 修 CSS：占比条 `.mt/.mf` 需 `display:block`（初版用 span 默认 inline 导致蓝条不显示，截图核对时发现并修复）。
- `tests/test_dsm_pipeline.py` 新增 `test_10_business_mix_contract`：校验 schema/2025 年报/178 卡齐全/金样例（600519 茅台酒 86.77%、300750 动力电池系统 74.70%、605117 储能逆变器 42.68%）/首页契约串/权重未加 mix。

## 4. 改了哪些文件（按仓库列全路径）

- `china-quality-equity-research`：
  - `data/business_mix.json`（新增）
  - `pipeline/card_system/fetch_business_mix.py`（新增）
  - `pipeline/card_system/build_cards.py`、`pipeline/card_system/template.html`
  - `index.html`（重建，1,062,878 bytes）
  - `tests/test_dsm_pipeline.py`（+test_10）
  - `AI_HANDOFF/entries/2026-12-27_workbuddy-kimi_business-mix-v268.md`、`AI_HANDOFF/registry.json`、`AI_HANDOFF/HANDOFF_LOG.md`、`AI_HANDOFF/CURRENT_STATE.md`、`CHANGELOG.md`、`本期交付/AI协作与交接记录.html`
- 本地临时探针 `_ui_ov.html` / `_ui_biz*.html` / `_ui_*.png`：仅在工作区根目录视觉检查，未入库。

## 5. 测试与验证（必须写真实结果）

- `python -m unittest discover -s tests -q` → **Ran 10 tests ... OK**（含新 test_10）。
- Node 22 `new Function()` 解析首页内联脚本 → 通过；Chrome headless 截图核对桌面 1100×900 与 390px 手机宽度弹窗，占比条、文字、标签换行均正常。
- 金样例（2025 年报分产品）：贵州茅台 茅台酒 86.77% / 其他系列酒 13.19%；宁德时代 动力电池系统 74.70% / 储能电池系统 14.74%；德业股份 储能逆变器 42.68% / 储能电池包 31.35% / 光伏逆变器 8.62% / 热交换器 7.67%；吉比特 自主运营 62.74% / 联合运营 32.18%。
- 冻结红线：evidence.jsonl 10 行 `verified=0`、无 signoff、178 卡、偏好权重 40/25/15/10/10、J 不进分、高股息 v1.2.0 未改。

## 6. 提交、工作流与线上验收

- 公开仓业务与交接提交：`177f518b3f2c24585958f64d9d1e7fc1b3f939ce`（12 文件，`e7e60dcc` → `177f518b`，message `feat(business-mix): v2.6.8 ...`）。
- GitHub Actions `daily-delivery.yml`：dispatch run **`52125036387`**（headSha `177f518b`），**success**，CI 内 10 项测试通过、Pages 部署成功；CI 未产生新提交，远端 main 保持 `177f518b`（幂等生效）。
- 线上验收：`https://logic77lhl.github.io/china-quality-equity-research/` **200 / 1,062,906 bytes**（含 `靠什么赚钱`、`id="mix-data"`、`营收主力`、`分产品口径`、`东方财富 F10 主营构成`）；`本期交付/AI协作与交接记录.html` **200 / 365,031 bytes**（`const ENTRY_COUNT = 16;`、`data-eid="20261227-business-mix"`、`显示全部 16 条` 均在）。

## 7. 遗留问题、风险与建议的下一步

- 数据源为东方财富 F10 归集的年报主营构成，非逐家 PDF 手工核对；个别公司原表分类重叠（前 4 项之和 >100%）已在页面明示「以年报原文为准」。如需进入正式证据台账，仍需按 A–H 流程回原文 S1 签认。
- 本批数据为静态快照（2025 年报），不随每日价格自动变化；若后续要随年报季刷新，手工运行 `fetch_business_mix.py` 并复核 diff 即可。
- 回滚方法：revert 本次 v2.6.8 提交，或删除 `data/business_mix.json` 后重建首页（模板会自动降级为空数据）。
