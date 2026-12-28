# 观企 · 公司卡片目录

> **在线工作台（手机/电脑浏览器直接打开）：** https://logic77lhl.github.io/china-quality-equity-research/

> **多电脑 / 多手机 / 多 AI 交接与过程记录（新增）：**
> - 在线可读总览页（手机直接点）：[本期交付/AI协作与交接记录.html](https://logic77lhl.github.io/china-quality-equity-research/本期交付/AI协作与交接记录.html)
> - 仓库目录与规则 Markdown：[`AI_HANDOFF/`](https://github.com/logic77lhl/china-quality-equity-research/tree/main/AI_HANDOFF)（新接手 AI 先读 `AI_HANDOFF/CURRENT_STATE.md`、`PROTOCOL.md`、`REPO_MAP.md`、`HANDOFF_LOG.md`）
> - 相关仓：`logic77lhl/daily-stock-metrics`（Public，数据采集 DSM）、`logic77lhl/guanqi-research`（**Private**，研究执行工作台私有仓，已于 2026-12-28 治理同步至 `bff71e6` / tag `v2.1.2-research-2026-12-28`；公开仓与私有仓分工详见下方「## 0.」节）
> - **MCP 协同（v2.6.12 起）**：已接入 GitHub、腾讯自选股、通达信、智能体邮箱 4 个 MCP。换电脑/手机 AI 优先用 GitHub MCP 直接读写仓库（免本地 `git clone`），用法与行情/公告/邮箱工具的实测约束统一见 [`AI_HANDOFF/PROTOCOL.md`](https://github.com/logic77lhl/china-quality-equity-research/blob/main/AI_HANDOFF/PROTOCOL.md) 第 7 节。

一页看清「这个名单一共有哪些公司」，点任意一家打开统一公司卡片：五句基本面判断、主营 1/2/3/4 与营收占比、近 10 年技术面 K 线与均线/J 副图（按需加载单股数据）、FCF 与风险、近 5/10 年财报分红、要验证的事（附最新公开公告线索与一键复制 AI 核查指令）。首页「延伸页面」可进入 **高股息介入观察**、**每日复核简报**（随 CI 自动刷新）与 **AI 协作交接记录**；技术面 K 线与公开公告索引已接入 `daily-delivery.yml` 自动日更（带失败回滚护栏，不覆盖成旧数据）。

## 0. 公开仓与私有研究仓的分工与同步状态（换电脑 / 换 AI 必读）

本项目有两个放研究代码与数据的仓库，可见性完全不同。**没有权限的设备或外部 AI（例如未登录 GitHub 授权的 ChatGPT 网页）打不开私有仓，只能看公开仓。**

| 对比项 | 本公开仓 `china-quality-equity-research`（Public） | 私有研究仓 `guanqi-research`（**Private**） |
|---|---|---|
| 地址 | https://github.com/logic77lhl/china-quality-equity-research | https://github.com/logic77lhl/guanqi-research （未授权访问会 404） |
| 定位 | **交付面与在线工作台**：Pages 在线页面、178 家公司汇总卡片、规则配置、每日自动流水线 | **研究执行工作台**：A–H 深研产线源码、公司档案与草稿台账、季度复核计算脚本 |
| 放什么 | `index.html` 与 `data/company_cards.json`（178 家汇总卡片）；`pipeline/research-system/config/*.json`（价格层/高股息/季报规则）；`pipeline/` 精简产线（含 `dividend_review.py`、`market_review.py` 等）；`本期交付/` 快照；`AI_HANDOFF/` 交接记录与 `private_repo_manifest.json` / `private_repo_summary.json`（私有仓文件目录清单与精简摘要，均不含正文） | `src/`、`tests/`（105 项 pytest）；`scripts/` 完整产线（含 `periodic_review.py` 季报计算、`research_kit/`、`batch_p1_draft.py`、`pre_sync_check.py` 等）；`config/`；`requirements.txt`；`research/<代码>-<名称>/` **104 家公司** A–H 研究档案、`evidence_ledger_draft.jsonl` 草稿台账（`verified=0`）与审计脚本；研究设计与验收 `docs/*.md` |
| 不放什么 | **故意不放** 104 家完整深研底稿/草稿台账正文、`research_kit` 与 `periodic_review.py` 源码、任何原始 PDF / PDF 全文文本、任何密钥 | **故意不放**（`.gitignore` 强制排除）`research/**/raw/` 原始 PDF 与接口缓存、`research/**/audit/text/` 全文提取、`output/` 本地产物与留档、`docs/screenshots/`、`.venv/`、`.env*`（注：`research/300750-宁德时代/audit/*.txt` 的 17 个小片段是审计摘录，非 PDF 全文，已在私有仓入库） |
| 当前同步状态（2026-12-27） | 远端 `main` 持续由流水线/AI 提交更新，最新见 `git log -1` | **2026-12-27 完成补同步并加固**：当前 `main` = **`bff71e6ed9beb8155ac6dc3041688bf14d7cbc08`**，标签 **`v2.1.2-research-2026-12-28`**（**1,183** 个跟踪文件；首次补同步 `5911b60` / tag `v2.1.0-research-2026-12-27` 推 1,138 个文本文件前经密钥扫描 0 命中、本机 `pytest` **105 passed**；本次追加 `requirements.txt`、`scripts/pre_sync_check.py`、`.github/workflows/redline-check.yml` 与 README 说明）。此前远端停在 12-24 `ff1afe6`。 |

**换电脑 / 换设备怎么拿全：**
1. 只克隆本公开仓 → 得到在线工作台与全部规则/快照/交接记录，日常卡片使用与规则测算足够；本地跑公开仓单测：`python -m unittest discover -s tests -v`（纯标准库，9 项）。
2. 若授权并有权限克隆**私有仓**（建议目录名 `research-system`）→ 得到完整深研代码、105 项测试与 104 家公司研究档案/草稿台账。先建本机 venv 并安装 `requirements.txt`（`pytest` / `requests` / `pypdf` / `pymupdf`）；推前可跑 `python scripts/pre_sync_check.py --compile`（纯标准库，私有仓 CI `redline-check.yml` 每次 push 也自动跑）。**注意**：原始 PDF、`raw/` 接口缓存、`output/` 与截图都**不在 GitHub**，需要在新机重新采集或从原机拷贝；干净 clone 没有 `output/` 时直接跑 `pytest tests -q` 会因缺本地生成物出现大量失败/报错（实测 53 passed / 13 failed / 39 errors），只有本机带 `output/` 时才是 105 passed（详见私有仓 README）。
3. **推荐的旧雷达目录布局**（旧脚本 `config.json` 默认相对路径；两台用途不同的公开仓克隆不要混用）：
   ```
   <工作区>/
     research-system/                          # 私有仓 guanqi-research clone（日常开发用 main）
     china-quality-equity-research/            # 本公开仓 clone（留在 main，日常开发/查看）
     github_repo/
       china-quality-equity-research/          # 仅供旧雷达读取的第二个 clone 或 git worktree，固定 tag v2.1.1（不要在这里切回 main）
       daily-stock-metrics/                    # DSM 公开仓 clone
     .venv/                                    # 每台机器重建，Windows/Linux/Mac 的 venv 不可混用
   ```
   旧雷达 `config.json` 的 `radar_repo` / `dsm_repo` 指向 `github_repo/...`，且 `v2.1.1` 只是历史快照 tag；不跑旧雷达时可不建 `github_repo/` 这两份，不影响 DSM 在线产线。
4. 若使用的是**没有私有仓权限的外部 AI 或手机网页** → 先读公开仓 [`AI_HANDOFF/private_repo_summary.json`](AI_HANDOFF/private_repo_summary.json)（约 2–3KB：目录计数、关键入口是否存在、commit/tag 与可见性校验，**不含正文**），需要逐文件路径时再读 [`AI_HANDOFF/private_repo_manifest.json`](AI_HANDOFF/private_repo_manifest.json)（约 183KB，1,183 条 path/size/blob_sha，仍不含正文）。两个文件由 `AI_HANDOFF/update_private_manifest.py` 生成；该脚本会强制校验 origin 精确匹配、工作区干净、远端 `main` 与 tag 都指向本地 HEAD，并实时向 GitHub 查询可见性为 `private`。外部 AI 要读私有文件正文，必须在有私有仓访问权限的环境（本机或已授权连接器的客户端）中运行。
5. **严禁反向搬运**：不要把私有仓的研究草稿正文、草稿台账或 PDF 原文复制/推送到本公开仓，也不要把私有仓改成 Public（涉及第三方数据许可与版权，且违背草稿隔离设计）。

## 1. 数据怎么来（采集在 DSM，推过来）

- 行情与财务数据均由姊妹仓库 `logic77lhl/daily-stock-metrics`（DSM）按外部心跳每交易日 16:35 采集：
  - `metrics_{date}.csv`：178 家日/周/月 KDJ-J、收盘价与估值；
  - `_fin_cache/fundamentals.csv` / `dividends.csv`：季报/年报（营收、归母、ROE、毛利率、净现比）与每股分红历史；
  - `_fin_cache/cashflow.csv` / `balance.csv`：2025 年起新接入的现金流量表（经营现金流净额 OCF、购建长期资产 capex 等）与资产负债表（总资产、归母净资产、货币资金、有息负债等），年报口径，用于卡片派生 FCF 与净现金；
  - `_fin_cache/income.csv`：利润表年报（利润总额、利息费用、资产减值/信用减值），用于派生 EBIT 利息保障与减值；`_fin_cache/sbc.csv`：2025 年报股份支付费用静态缓存（178 家，附注抽取，含 found 92 / none 84 / unparsed 1 / missing 1）；
  - 北交所 920 段由 DSM 用新浪日 K 兜底。
- **DSM 写完 `DONE` 并推送后，直接 `workflow_dispatch` 推本仓库的 `daily-delivery.yml`**，附上采集日期与运行 ID；本仓不再轮询 DSM，只保留手动刷新入口：[Actions → daily-delivery → Run workflow](https://github.com/logic77lhl/china-quality-equity-research/actions/workflows/daily-delivery.yml)。
- 本仓 `pipeline/`（纯 Python 标准库、零 pip 依赖）重建：`data/company_cards.json` + 首页 `index.html` + 价格层/变化页，再发布 GitHub Pages。同一份数据幂等跳过空提交；拉取失败保留上一版并在页面标警告。

## 2. 页面怎么用

1. **搜索 / 筛选**：输入公司名、代码或行业；按核心/季报红/偏好分≥70/5 年 ROE≥20%/分红率≥50%/有完整十年财报/FCF>0/净现金>0 筛选，也可点列头或右上角下拉排序（默认按**观企偏好分**从高到低）。
2. **点公司看卡片**：观企偏好分（总分、名次、五维条形拆解、缺失项）→ FCF 与资产负债（FCF、OCF、capex、FCF 收益率、近 5 年累计 FCF、净现金、有息负债率、流动比率等；金融 10 家仅展示 OCF 与总资产/净资产/货币资金）→ 利息保障 · 减值 · 股份支付 · 52 周回撤（EBIT/利息费用/利息保障、减值损失合计与减值/归母、股份支付费用与股份支付/归母、52 周高低与距 52 周高%）→ 核心指标（5 年 ROE 最低/均值、ROIC、净现比、毛利率、分红率、PE 分位）→ 近 5/10 年营收与归母图/表 → 最近 8 季度 → 分红明细 → 首要验证点与护城河待验证问题。德业股份附完整深研档案摘要（草稿）。
3. **颜色怎么读（两套色系不混用）**：
   - 季报复核（财报层，季度更新）：**红** = 风险触发（如累计归母同比 ≤ −30%、单季亏损、ST，须 15 个交易日内回原文核对）；**黄** = 关注项触发（累计归母 ≤ −10%、净现比 ≤ 0.6、毛利率降 ≥ 3pct 等）；**绿** = 无触发。
   - J 信号（价格层，每日更新，KDJ(9,3,3)）：**蓝** = 日线 J<20 超卖或三周期共振超卖（观察）；**紫** = 日/周/月 J 同时 <0 共振新低；**橙** = 日线 J>80 超买；**灰** = 中性 / 上市不足 120 交易日数据不足。顶部图例有同样说明。
4. **两层并列**：财报层季报三色（季度更新，规则 `pipeline/research-system/config/review_rules.json` v1.0.0；季度执行脚本在私有/本地 `research-system`，公开仓用 `output/periodic_review/` 快照）与价格层 KDJ-J（每日更新，`pipeline/research-system/config/market_review_rules.json` v2.0.0，月线/周线红黄绿已撤）并列展示、不互相抵消。

## 观企偏好分（仅用于研究复核顺序）

五个维度加权到 0–100，各子项先换算成名单内百分位（越高越靠前），缺失记 50 中性并在卡片标注：

| 维度 | 权重 | 子项 |
|---|---|---|
| 质量 | 40% | ROE 5 年均值、ROE 5 年最低、ROIC 5 年均值、5 年累计净现比（各 1/4） |
| 估值 | 25% | 1/PE 55% + PE 5 年分位 45%（分位越低越便宜） |
| 股东回报 | 15% | 2025 分红率 50% + 股息率 50% |
| 成长 | 10% | 2026Q3 累计营收同比 50% + 归母同比 50% |
| 季报健康 | 10% | 季报绿 100 / 黄 55 / 红 10 |

- **J 信号不计入**：价格层只做独立筛选与展示，避免“超卖=买点”的暗示。
- 偏好分只回答“先复核谁”，**不是买卖建议、目标价或收益预测**；口径写在 `data/company_cards.json` 的 `pref_meta` 与卡片底部。

## FCF 与资产负债（年报派生，仅作研究信息，不进偏好分）

数据来自 DSM 的 `_fin_cache/cashflow.csv` + `_fin_cache/balance.csv`（东财 datacenter 公开接口，年报 12-31 口径，单位亿元），由 `pipeline/card_system/build_cards.py` 派生到每张卡的 `fcf` / `balance` 字段与 `fcf_meta`，覆盖 178/178 家：

- **FCF** = 经营现金流净额（`NETCASH_OPERATE`）− 购建固定资产、无形资产和其他长期资产支付的现金（`CONSTRUCT_LONG_ASSET`）；另给 `FCF/营收`、`FCF/归母`、`FCF 收益率 = FCF ÷ 总市值`、`capex/营收`、近 5 年累计 FCF 与正向年数。不扣并购支出。
- **净现金** = 货币资金 − 有息负债（短期借款 + 长期借款 + 应付债券 + 一年内到期非流动负债）；另给净现金/市值、有息负债率、流动比率、商誉/归母、应收/营收、存货/营收。
- **金融业 10 家（7 银行 + 3 保险，模板 B/I/S）**：`FCF`、净现金、流动比率不适用（capex 无经济含义、存款是负债），`applicable=false`，仅展示 OCF 与总资产/归母净资产/货币资金，**不以 0 替代**、也不进入 `FCF>0` 筛选。
- **缺失处理**：缺失字段显示「—」且不参与筛选；模板 G 四项有息负债原表均为空（东财对 0 值行不返回）时按 0 计并在卡片注明（`debt_zero_assumed`，5 家：同花顺、美亚光电、凌霄泵业、福斯达、三生国健）；近 5 年不足 5 个年报会标 `short_history`，不补 0。
- **不进入观企偏好分权重**：FCF 与 balance 是信息增强，偏好分仍为质量 40 / 估值 25 / 回报 15 / 成长 10 / 季报健康 10；筛选「FCF>0」（152 家）与「净现金>0」（124 家）为独立入口，不改变偏好分。
- 2026-12-26 快照：178/178 卡已接入；FCF 适用 168 家，FCF 为负 16 家（比亚迪、中国核电、大秦铁路、工业富联、立讯精密等扩张期或重资产）；覆盖口径见 `fcf_meta.coverage`。

## 利息保障 · 减值 · 股份支付 · 52 周回撤（年报/日线派生，仅作研究信息，不进偏好分）

数据来自 DSM `_fin_cache/income.csv`（利润表年报）、`_fin_cache/sbc.csv`（2025 年报 PDF 附注一次性抽取）、`metrics` 日线尾 250 根，由 `pipeline/card_system/build_cards.py` 派生到每张卡的 `income` / `sbc` / `drawdown52` 字段与顶层 `risk_meta`：

- **EBIT 与利息保障**（非金融 168 家，其中 161 家可算利息保障；7 家利息费用缺失或 ≤0 记 —）：`EBIT = 利润总额 TOTAL_PROFIT + 利息费用`；利息费用优先 `FE_INTEREST_EXPENSE`（财务费用—利息费用），缺失回退 `INTEREST_EXPENSE`；`利息保障 = EBIT ÷ 利息费用`（利息费用 ≤0 或缺失 → —）。金融 10 家（模板 B/I/S）不适用（利息支出是主营成本）。
- **减值**：`减值损失 = 资产减值损失 + 信用减值损失`（损失为正；东财 `*_LOSS` 损失为正 / `*_INCOME` 收益为正，只填一套，统一折算为损失口径）；另给 `减值/归母`。银行/保险的信用减值即拨备计提。
- **股份支付费用**：2025 年报「股份支付」附注合计（权益结算 + 现金结算，按单位换算为元；负数为冲回）；`found` 92 家 / `none`（年报披露不适用记 0）84 家 / `unparsed`（有提及未识别金额，显示 —）1 家 / `missing`（缺 2025 年报，显示 —）1 家（嘉立创 001232，2026 年上市）。
- **52 周回撤**：`52周最高/最低 = 日线尾 250 根 high_max / low_min`；`距52周高% = (最新收盘 ÷ 52周最高 − 1)×100`（≤0；不足 60 根显示 —）。当前线上 metrics 尚未含 52 周三列，卡片暂标注「待 DSM 下一交易日更新」。
- **缺失处理**：缺失显示「—」不当 0（仅 `none` 记 0）；不进偏好分权重，偏好分仍为质量 40 / 估值 25 / 回报 15 / 成长 10 / 季报健康 10。
- 2026-12-27 快照：`risk_meta.coverage` → income 178 / EBIT 161（金融 10 家及其他利息费用 ≤0 或缺失）/ 减值 178 / SBC found 92 · none 84 · unparsed 1 · missing 1 / 52 周 0（待下一交易日 metrics 更新）。

## 高股息 / 股东回报介入复核（A/B/C/D，规则 v1.2.0）

独立于偏好分的第二套研究口径，规则在 `pipeline/research-system/config/dividend_review_rules.json` v1.2.0，引擎 `pipeline/research-system/scripts/dividend_review.py`（纯标准库，每日流水线自动重跑），产物在 `pipeline/research-system/output/dividend_review/` 并同步一份到 `本期交付/`，入口为 `本期交付/高股息介入观察-2026-12-26.html`。

判定顺序（固定）：资产类型（金融 / 强周期 / 其他）→ 数据完整性（缺项封顶 C）→ 一票否决（D）→ 待解项（B2）→ 主锚股息率 vs 门槛。

| 等级 | 含义 | 条件 |
|---|---|---|
| **A** | 研究条件齐备 | 无否决、无缺项、无待解项，且主锚股息率 ≥ 6% |
| **B1** | 资产合格，价格未到 | 同上但主锚股息率 < 6%（near：≥5%，far：<5%） |
| **B2** | 资产基本合格，有待解项 | 存在任一待解项（季报黄、5 年 OCF 覆盖 0.6–1.0、2025 分红率 >100%、连续派现 <5 年、近 5 年中断 1 年、强周期中位化、**v1.2.0 红旗层**：分红率 90–100%、FCF 收益率 < 股息率、2025 单年 OCF < 当年分红、盈利为负、有息负债/归母 >100%、商誉/归母 >30%、(应收+存货)/营收 >60%） |
| **C** | 观察等待 | 有缺项（金融缺资本充足率/偿付能力 10 家、近 5 年派现 <3 年、可用年报 <4 年、无 5 年 OCF 覆盖、季报红但未达 V4） |
| **D** | 质量否决或当前不具备条件 | V0 无分红、V1 5 年 OCF 覆盖 <0.6、V3 近 5 年中断 ≥2 年或 DPS 削减 ≥50% ≥2 次、V4 季报红且 Q3 累计归母 ≤ −20%、V6 ST |

- **主锚 DPS**：非强周期 = 2025 年度（中期+年度，实施或已通过）每股现金分红；强周期 24 家 = 近 10 年实施分配 DPS 中位数（正常化，不用周期顶部当年值）。主锚股息率 = 主锚 DPS ÷ 现价，只用年度口径；TTM 与东财「近12月股息率」仅作对照列。
- **条件化观察阈值** = 主锚 DPS ÷ 6%（现价 ≤ 阈值表示主锚股息率达到正常门槛），不是目标价；压力测试：DPS ×0.8 ≥4%、×0.7 ≥3%。
- **5 年 OCF 覆盖（v1.1.0 起）**：`Σ 现金流量表年度经营现金流净额（NETCASH_OPERATE，年报 12-31，合并口径） ÷ Σ（实施 DPS × 当年总股本）`，来自 DSM `_fin_cache/cashflow.csv`；仅某年度现金流表缺失才回退 `净现比 cfoToNp × 归母净利润` 估算并在行/CSV 标 `ocf_basis`（actual / mixed / est）。当前 168 家非金融全部 actual、5/5 个年报；阈值（V1 <0.6、弱覆盖 0.6–1.0）与 v1.0.0 相同。
- **红旗层（v1.2.0）**：参考公开红利安全筛查思路，只新增 7 个待解项 flags，**全部落 B2、不新增 D 否决、不改既有阈值/主锚/排序**（main 配置可逐项 `enabled=false` 禁用）：`payout_90_100`（分红率 90–100%，13 家）、`fcf_yield_below_div`（FCF 收益率 < 股息率，56 家）、`ocf_below_div_latest`（2025 单年 OCF/当年分红 < 1.0，14 家）、`profit_negative`（归母 ≤ 0，0 家）、`leverage_high`（有息负债/归母 >100%，9 家）、`goodwill_high`（商誉/归母 >30%，4 家）、`working_capital_high`（(应收+存货)/营收 >60%，19 家）；金融 10 家不适用后四项与现金流项。当前共 82 家有 ≥1 个新红旗（1 个 58 家 / 2 个 16 家 / ≥3 个 8 家）。
- **新增派生列（每行）**：`ocf_cover_fy`、`fcf_payout_fy_pct`、`dps_cv_5y`（175 家非空）、`dps_cagr_5y_pct`（138 家）、`net_debt_to_equity_pct`、`g_used_pct`、`implied_return_pct`、`implied_spread_pp`；CSV 对应新增「2025单年OCF覆盖」「2025FCF派息率%」「DPS5年变异系数」「DPS5年CAGR%」「有息负债/归母%」「隐含回报g%」「隐含要求回报率%」「隐含回报-r_req(pp)」。
- **隐含要求回报率（仅对照，不是目标价）**：r = 主锚股息率 ×(1+g) + g，g = 5 年实施 DPS CAGR 截断在 [0, 3%]，强周期（主锚已是 10 年中位）g=0；仅与估值提醒 `r_req%`（核心 6.5 / 其他 7.5，105 家）对照并给 `implied_spread_pp`。176 家可算、105 家可比、82 家隐含回报率低于要求回报率。
- **J 信号不参与判定**（`J 超卖 ≠ 买点`）；本规则只输出研究介入条件与等待信号，**不输出买卖建议、目标价或仓位**，A 也不是买入指令。
- 2026-12-26 快照基线（v1.2.0）：**A 0** / B1 23（near 4：华域汽车 5.98、吉比特 5.81、洪城环境 5.07、中国国贸 5.04；far 19）/ B2 113（near 16）/ C 13 / D 29；主锚股息率 ≥6% 仍 12 家（其中 9 家 B2 near、3 家 D）；V1 否决 2 家（688213 思特威、301200 大族数控）不变。相对 v1.1.0（A 1 / B1 44 / B2 91 / C 13 / D 29）22 家等级变化：600398 海澜之家 A→B2 near（分红率 90.9% 触发 `payout_90_100`），另 21 家 B1→B2（含 2 家 B1 near：双汇发展、华荣股份）；差异清单见 `pipeline/research-system/docs/高股息规则v1.2-红旗层-差异清单-2026-12-27.md`。

## 3. 边界与红线

- `J 超卖 ≠ 买点`；下跌趋势中 J 可钝化。不输出买卖建议、目标价，不自动修改研究结论与证据台账。
- 偏好分只是研究复核排序（不含 J 信号），不构成投资结论；证据台账 10 条不变。
- 146 张初筛任务卡 + 59 张 P1 = 205 张；证据台账 10 条、`verified=0`、无人工签认台账。
- 除德业草稿外，其余公司卡片展示「首要验证点 / C 维护城河待验证问题」，不臆造护城河结论；自动流水线不改写研究状态（当前 178 家中 163 家「未研究」、15 家「已入总单」）。
- 估值提醒 2.2、研究队列工作台、P1 深研卡为季度快照产物，保留在 `本期交付/`。

## 4. 目录

- `index.html`：唯一入口「公司卡片目录」（自包含 HTML，无 Markdown 混排）
- `data/company_cards.json`：178 家公司结构化卡片数据（含 `pref` 偏好分、`fcf`/`balance` FCF 与资产负债、`income`/`sbc`/`drawdown52` 风险派生字段，以及顶层 `pref_meta`/`fcf_meta`/`risk_meta`）
- `AI_HANDOFF/`：多电脑 / 多手机 / 多 AI 的交接规范、当前状态快照、历史任务过程记录（`entries/`）与机器可读索引（`registry.json`）；在线可读版为 `本期交付/AI协作与交接记录.html`
- `本期交付/`：价格层看板、估值提醒 2.2、季度变化与待办、研究队列工作台、P1 深研卡、高股息介入观察（A/B/C/D）、AI 协作与交接记录页
- `pipeline/`：自包含每日刷新产线（`python pipeline/run_daily.py`）：DSM 拉取 → 卡片/首页 → 高股息复核 → 产物同步 → AI 交接 HTML；`pipeline/card_system/` 公司卡片生成器；`pipeline/research-system/` 价格层/季报/高股息规则与脚本
- `pipeline/research-system/output/dividend_review/`：高股息复核 json / csv / md / html 四件套（每日重算）
- `tests/`：离线单测、链接与红线检查（当前 `test_01`～`test_09` 共 9 项）
- `data/price_history/`：每日价格层 JSON 归档

旧版估值提醒雷达 v2.1.1 完整保留在 Git tag **`v2.1.1`**（指向 `f95f65a`）与提交历史；当前 `main` 工作树自 v2.2（`544da2c1`）起为观企交付结构。因此 `本期交付/第三方审计说明书-china-quality-equity-research-v2.1.1.md` 与《项目全链路审计总结-2026-12-24》里的 `data/snapshots/`、`docs/03-valuation-alert/` 等路径属于当时快照/tag，**不在当前 main 目录树中**（复现请 `git checkout v2.1.1`）。
