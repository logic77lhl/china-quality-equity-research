# 变更记录

## v2.7.1 — 2026-12-28

- **公司卡片点进去的六个页签按「结论先行、事实可查」重做**（只改 `pipeline/card_system/template.html` 与 `index.html`，数据、偏好分与规则未动）：
  - 「一眼看懂」→「结论与反方」：去掉五行标签与首屏复核分，改为规则生成的正文（生意 → 盈利与波动 → 分红 → 家底 → 价格），「最该怀疑」单独高亮；复核分拆解、关键数字、近 5 年 ROE 走势收进折叠区。
  - 正文新增自动提示：季报灯「正常」但最新单季营收或归母已同比转负（全站 21 家，如吉比特 2026Q3 单季营收 -10.1% / 归母 -13.3%）、2025 分红率超 100%（3 家，如五粮液 223.6%）、分红中断或超三成下调（如格力 2017 年未分红、吉比特 2023 年每股分红 17→7 元）、商誉/应收/有息负债偏高、账面净现金为负。
  - 「盈利与分红」：新增「10 年记录一句话」（10 年归母均值/最差/最好、分红是否中断或下调）；分红明细不再过滤每股分红为 0 的年份，断档直接显示「未分红」，早于首次分红的年份不判未分红。
  - 「证据与待核实」：公告核查线索提前到首位；季度表同比拆为「累计 / 单季」两列（单季为负标琥珀色）；研究草稿台账收进折叠并改为进度说明；删去 163 家通用的模板化护城河问句；「复制 AI 核查指令」降为折叠里的可选按钮；研究状态与「未形成独立复核结论」改为读者能懂的话。
  - 「家底与现金」：新增「家底一句话」；首屏 KPI 只留净现金、净现金/市值、自由现金流及收益率、流动比率等，还息能力（如吉比特 1871.7 倍）等失真指标收进展开区；现金流/风险口径注脚去掉混入的偏好分权重说明。
  - 「价格与报价」：新增「价格与估值参照」（市盈率对照格雷厄姆 16 倍历史参照上限、5 年分位、市净率与净现金占市值），K 线与价格信号排在其后并标注「仅作市场报价记录」。
  - 「生意与结构」：补一段主营结构事实（前两大占比、毛利率差异、海外占比），未深研公司明确写「不下护城河宽窄结论」。
- 全量 178 家生成文本异常扫描（undefined / NaN / —% / 标点粘连）结果为 0；`test_04`、`test_08`、`test_11` 契约同步新页签与文案，15 项测试全过。

## v2.7.0 — 2026-12-28

- **一次性清理 104 份草稿台账（私有仓 `bff71e6` / tag `v2.1.2-research-2026-12-28`）**：扩展 `assertion_type` 合法类型 `claim`（二手主张）并加校验红线「S3/S4 不得标 fact」；200 条 F02 S3 归集主张由 fact 正名为 claim，99 条（含原 28 条 insufficient）F08 接口合计分红由误标 S1/fact 更正为 S3/claim 并拆清参考页码与合计来源（同步修正生成器 `batch_p1_draft.py` 源头）；宁德时代 4 条已改 statement 的勘误刷新 `audit_status`（原错误归档 `prior_audit_status`）；全部 1609 行 `review_status` 统一；`verified` 恒为 0，正式 10 行台账不动。
- **104 份草稿进度挂到公开卡片**：新增 `data/draft_summary.json`（仅计数不含正文，104 家）与生成脚本；`build_cards.py` 挂 `draft` 字段与 `research_status` 状态，「要验证的事」显示台账进度；公开 CI 直接读取仓库内摘要，不依赖私有仓访问。
- **偏好分修复分红透支奖励**：分红率 >100% 时有效分红率按 100% 封顶、回报子分 `ret` 封顶 50 中性（五粮液 ret 96.3→50.0、总分 54.3→47.4），与高股息 `payout_over_100` 红旗对齐；金融 10 家「50 中性压分」经实测为反证（剔除 50 后 10 家分数全降），保留原 `PREF_NEUTRAL=50` 规则并在口径说明中写清。
- **高股息规则升 v1.3.0（公私同步）**：`cyclical_normalized` 从质量红旗 `flags` 移出改为 `cyclical_note` 展示列，不再一刀切锁 B2；主锚 10 年中位 DPS 与阈值不变。基线由 A0/B1 23/B2 113/C13/D29 变为 **A0/B1 32/B2 104/C13/D29**（9 家零红旗强周期股回到 B1）。`test_06` 基线同步更新。
- **私有测试摆脱本机 `output/` 与外部快照硬依赖**：新增 `tests/conftest.py` 声明各集成测试所需文件，缺失时显式 skip 并打印缺失路径；私有 CI 新增 `pytest` 测试步骤。干净环境/云端实测 **26 passed, 79 skipped, 0 failed**，本机带产物 **105 passed**；私有 README 更新。
- **CI 鲜度透明与定时兜底**：新增 `write_refresh_status.py` 生成 `data/refresh_status.json`，简报顶部显式展示 K线/公告日期及是否落后（不再静默用旧数据）；公开仓 `daily-delivery.yml` 增加 `schedule`（工作日 UTC 09:30 / 北京 17:30）兜底触发。
- **文档与本地 git 收口**：`CURRENT_STATE.md` 原「9 项 OK」更正为 15 项 OK，核对时间与私有提交/tag/规则版本同步；公开与私有本地 git 分支均用离线对象重建精确对齐远端 HEAD 且工作区干净。
- **交付面三处小修**：高股息页可见口径段由「v1.2.0 红旗只落 B2」改为「v1.2.0 起红旗只落 B2 待解项、不新增否决（v1.3.0 仅把强周期口径提示移出红旗，阈值与快照基准不变）」；产物文件名改用 `{date}` 占位符，由 `dividend_review.py` / `run_daily.py` / `build_cards.py` 按 `snapshot.scan_as_of` 展开（快照更新后文件名自动跟随，不再写死 2026-12-26），md 标题日期同步取快照日；补齐本地公开仓缺失的祖先 commit/tree/blob 对象，`git log` / `git show` 恢复可用。
- **首页表格布局微调**：数值列（# / 复核分 / 5年盈利 / 市盈率 / 分红率）由右对齐改为居中，首末列补 18px 内边距，表格与筛选栏左右对齐不再贴边；新增 ≤980px 断点隐藏「行业 / 分类」列并收紧单元格内边距，避免窄屏横向溢出。仅模板与 `index.html` 变更，数据与规则未动。
- 新增 `test_14`、`test_15`，共 **15 项公开契约测试全过**。冻结约束仍守：偏好总权重 40/25/15/10/10、J 不进分、min_bars=120、证据台账 10 行 `verified=0`、不输出买卖建议与目标价。

## v2.6.12 — 2026-12-28

- **接入 4 个外部 MCP（GitHub / 腾讯自选股 / 通达信 / 智能体邮箱）并固化使用规范**：`AI_HANDOFF/PROTOCOL.md` 新增第 7 节（跨设备 GitHub MCP 免 clone 读写与 CI 触发、自选股/通达信 K 线与 KDJ 口径差异、`min_bars=120` 门槛不改、不接目标价卡片、`wenda` 慢且需本地日期过滤、Agent Mail 确认机制与配额、自选股写操作纪律）。
- **K 线与公告随 CI 自动日更**：`daily-delivery.yml` 新增带护栏的刷新步骤（K 线刷新器重构为集中落盘 + 单家失败沿用旧文件 + 日期不倒退，覆盖 <170 家自动 `git checkout` 回滚旧文件），解决技术面 K 线停在静态快照需手工刷新的问题；`_site` 与 `git add` 同步纳入 `data/kline`、`data/price_kline.json`、`data/notices.json`。
- **「要验证的事」升级为可核查页**：新增 `fetch_notices.py` 抓取 178 家公开公告索引（东财公告接口，标题/日期/分类/公开详情页链接，`data/notices.json` 178/178 覆盖、1424 条）；卡片内按需加载展示最近 6 条公告线索（点击打开公开详情页），并新增「复制 AI 核查指令」一键复制带上下文与 MCP 纪律的核查提示词。
- **新增每日复核简报页**：新增 `build_brief.py` 生成 `本期交付/每日复核简报.html`（幂等、不写墙钟时间；季报层与价格层分开呈现、价格偏冷名单按日 J 排序并附近 250 根日 K 自算「距高点」、季报需核查 21 家附最新公告线索），首页「延伸页面」增加入口；为邮件推送通道提供 HTML 内容基础（收件邮箱待用户提供）。
- **自选股只读核验与分组同步**：自选股 `data_technical` 批量日 J 与卡片对账 177/178 偏差 ≤0.01；新建自选分组 `9`「观企全部卡片」（178 家）与 `10`「观企季报核查」（21 只红灯股 + 2 只对照股，受接口 remove 语义限制如实记录）。
- 新增 `test_13`，共 **13 项契约测试全过**；未改偏好权重、规则 v2.0.0、高股息规则 v1.2.0 与 10 行 `verified=0` 证据台账。

## v2.6.11 — 2026-12-28

- 技术面「数据不够多」扩充：K 线从近 250 根扩到 2016 年以来长期序列（178/178 覆盖，中位 2700 根），周期档扩为近 3 月 / 1 年 / 3 年 / 5 年 / 10 年（>320 根自动切收盘线+高低区间视图）。
- 数据源改为新浪日线 + qfq.js 乘法因子换算前复权（腾讯接口批量 501；乘法前复权恒正、除息收益率连续），自算日 J 与卡片日 J 偏差中位 0.0。
- 叠加 MA20/60/120 均线开关（蓝/紫/橙）与 KDJ 日 J 副图（20/80 虚线阈值）；「距一年高点」在 DSM 未下发时按近 250 根日 K 自算兜底，展示当前区间涨跌幅。
- 性能优化：K 线拆为 `data/kline/<code>.json` 单股按需 fetch，首页不再内嵌日 K，体积从 2.91MB 降回约 1.08MB；CI Pages 白名单同步加入 `data/kline/`。
- `test_12` 升级至 schema 2.0，12 项契约测试全过；未改偏好权重、规则与 10 行证据台账。

## v2.6.10 — 2026-12-28

- **卡片新增独立「技术面」标签页（日 K 线 + 价格信号，只增呈现，不改规则/权重/冻结台账）**：按用户手机截图诉求，新增 `pipeline/card_system/fetch_price_kline.py` 抓取腾讯前复权日 K（174 家）并回退新浪不复权日 K（北交所 4 家），产出 `data/price_kline.json`（178/178 覆盖、92～250 根、截至 2026-12-25，1,841,572 bytes）；模板新增 `klineSvg`/`techHtml`，自绘 SVG 蜡烛图 + 成交量，默认「近 3 月」可切「近 1 年」，**A 股红涨绿跌**且与季报三色分开看，配价格信号、收盘价、距一年高点、日/周/月 J 与口径边界；`build_cards.py` 嵌入 `__KLINE_JSON__`（缺失降级 `{}`）；新增 `test_12_technical_tab_contract`，共 12 项通过。登记第 18 条交接记录 `20261228-technical-tab`。

## v2.6.9 — 2026-12-28

- **「一眼看懂」改造为「一页判断」（只改呈现，不改规则/权重/冻结台账）**：按用户「基本面优先」的选择，把原本散落的指标压成五句自动生成的判断——「靠什么赚钱（2025 年报分产品前两项与占比）/ 赚钱稳不稳（5 年盈利均值、最低、营收起止 + 5 根 ROE 迷你趋势条）/ 回报与质量（分红、毛利、利润变现金、FCF 与净现金）/ 现在贵不贵（市盈率、5 年分位、价格信号）/ 最该怀疑（首要验证点与季报触发）」。原复核分拆解、8 个 KPI 与季报/J 值全部保留在折叠区；金融 10 家只显示经营现金流并标「金融业口径」；价格信号提示统一为「信号 ≠ 买点」。新增 `test_11_fundamentals_onepager_contract`，共 11 项通过。登记第 17 条交接记录 `20261228-fundamentals-onepager`。

## v2.6.8 — 2026-12-27

- **接入主营业务与营收构成（2025 年报口径，只增数据呈现，不改规则/权重/冻结台账）**：新增 `pipeline/card_system/fetch_business_mix.py`（东财 F10 `RPT_F10_FN_MAINOP` 主营构成，剔除「其中:」子项与内部抵减行，分产品/分行业/分地区各取收入占比前 4 项）与静态数据 `data/business_mix.json`（178/178 分产品、156 分行业、167 分地区，127,719 bytes）；`build_cards.py` 将 `__MIX_JSON__` 嵌入自包含首页；卡片新增「靠什么赚钱」标签页（一句话摘要 + 前 4 大业务占比条、收入亿元、毛利率 + 分行业/分地区 + 来源与分类重叠边界），「一眼看懂」补一行「营收主力」；`tests` 新增 `test_10_business_mix_contract`，共 10 项通过。登记第 16 条交接记录 `20261227-business-mix`。

## v2.6.7 — 2026-12-27

- **页面减负改版（只改呈现，不改业务规则、178 卡数据与冻结台账）**：按用户反馈「专业术语太多、页面说明文字太多、整体内容和排版还能优化」，默认可见说明收进折叠区（`颜色怎么读 · 口径与边界（点开）`），季报与价格标签改为「正常/留意/需核查」「偏低/新低/偏高/中性」；公司详情拆 4 个标签页并用口语短标题与短摘要，原口径名放在 `title` 与展开明细中；内部 15 种研究层级映射为「核心白马 / 细分冠军 / 周期资源 / 季度红灯」等短分类；手机端统计四项自适应、筛选结果计数独占一行不再裁切；交接页默认只显示最近 3 条并提供「显示全部 15 条」。9 项契约测试与 JS 语法检查通过，桌面与 390px 手机宽度截图核对通过。
- **交接留痕**：新增第 15 条 entry `20261227-ui-simplify`；修正 `AI_HANDOFF/HANDOFF_LOG.md` 中第 14 条误放于「历史 AI 参与谱系」表的错位。

## v2.6.6 — 2026-12-27

- **按第三方独立复核意见加固多设备/AI 交接链路**（不改业务规则、卡片数据与冻结台账）：
  - **私有仓（`logic77lhl/guanqi-research`）**：`main` `5911b60 → db54c82c6ca016db186058d8e6c812b43f55d8d6`，新 tag `v2.1.1-research-2026-12-27`（1,183 个跟踪文件）。新增 `requirements.txt`（pytest/requests/pypdf/pymupdf）、纯标准库 `scripts/pre_sync_check.py`（密钥特征、禁止入库路径、`data/evidence.jsonl` 10 行 `verified=0` 且无 `evidence_signoff.jsonl`、`--compile`/`--run-tests`）与最小私有 CI `.github/workflows/redline-check.yml`（每次 push/PR 跑静态检查+compileall）。README 写明干净 clone 无 `output/` 时 pytest 实测 **53 passed / 13 failed / 39 errors（105 项，均缺本地 output 产物）**、带 `output/` 才 105 passed；17 个 `research/300750-宁德时代/audit/*.txt` 是审计小片段摘录（非 PDF 全文）已入库。
  - **公开仓清单脚本加固（`AI_HANDOFF/update_private_manifest.py`）**：origin 精确匹配 `github.com/logic77lhl/guanqi-research`；要求工作区干净、分支 `main`、`--tag` 必填且本地/远端均指向同一 HEAD（`git ls-remote` 校验远端 main 与 tag）；`visibility` 不再写死而是用 `gh api` 实时查询并强制为 `private`；禁入路径扩至 PDF/raw/audit text/output/screenshots/venv/pycache/env/key/pem；新增顶层 `summary` 与精简文件 `private_repo_summary.json`（约 2–3KB，给无私有权限外部 AI 先读）。重新生成清单（1,183 文件 / 183,144 bytes，commit `db54c82c` / tag `v2.1.1-research-2026-12-27`）。
  - **幂等与行尾**：`build_cards.py` 除 `generated` 外内容未变时沿用旧 `generated`；`build_html.py` 去掉墙钟时间改为「最新条目时段」；两者写文件固定 `newline="\n"`；新增 `.gitattributes`（`* text=auto eol=lf`）并统一全仓文本为 LF，消除纯时间戳空提交与 CRLF/LF 整文件翻转 diff。
  - **文档对账**：修正公开 README `config/*.json` 路径为 `pipeline/research-system/config/*.json`、补充换机推荐目录树（`github_repo/` 两份旧雷达克隆固定 `v2.1.1`，勿与公开仓 main 混用）与依赖安装/干净 clone 测试说明；补齐条目 `20261227-private-sync-boundary` 的真实公开 commit/CI/run 52044686009 与验收；修正其起止时间；更新 `AUDIT_2026-12-27.md` 第 5 节 P5 陈旧表述；`PROTOCOL.md` 同步纪律加 `--tag` 与校验说明；`CURRENT_STATE.md` 同步到 v2.6.6。
  - `test_09` 扩展：校验 manifest 摘要/精简摘要一致性、tag 与 commit、`README.md`/`CURRENT_STATE.md` 同时含私有 commit 短 sha 与 tag、更宽禁入路径。公开仓单测仍 **9 项 OK**。
  - 上线：公开仓加固提交 `8f3633d8` → CI run `52061165214`（19s 成功，CI 内 9 项测试 OK）→ 流水线提交 `22d73ec6`（仅 `.cmd` 行尾归一）；私有仓提交 `db54c82c` / tag `v2.1.1-research-2026-12-27`。

## v2.6.5 — 2026-12-27

- **私有研究仓 `guanqi-research` 完成补同步，并在公开仓写明公开/私有边界**（仅文档与清单脚本，未改任何规则与卡片业务数据）：
  - 私有仓 `main` 从 `ff1afe6` 推进到 **`5911b600f2f99d2aef08b39cd5f00d4116a3c156`**，新增标签 `v2.1.0-research-2026-12-27`；本次补推 12-25～12-27 积压的 **1,138 个文本文件**（完整产线脚本/`research_kit/`/`periodic_review.py`、配置、测试、104 家公司 A–H 研究档案与草稿台账、设计/审计文档），推送前密钥扫描 **0 命中**、`pytest tests -q` **105 passed**、正式 `data/evidence.jsonl` 仍为 10 条 `verified=0`。私有仓远端可见性复核为 **private**，本地工作树已干净（0 未提交积压）。原始 PDF / `raw/` 缓存 / `audit/text/` 全文 / `output/` / 截图按 `.gitignore` 继续不入库。
  - **公开仓写明白边界**：`README.md` 顶部新增「## 0. 公开仓与私有研究仓的分工与同步状态（换电脑 / 换 AI 必读）」对照表（两仓各放什么/不放什么、换电脑三种角色怎么拿全、无权限外部 AI 限制、严禁把私有正文搬入公开仓）。
  - **无私有权限 AI 也能查私有仓目录**：新增 `AI_HANDOFF/private_repo_manifest.json`（由新脚本 `AI_HANDOFF/update_private_manifest.py` 生成，含 1,180 个已跟踪文件的路径/大小/blob sha 与 commit/tag，**不含正文**）与持续同步纪律（写进 `PROTOCOL.md`）。
  - 同步更新 `CURRENT_STATE.md`、`REPO_MAP.md`、`AUDIT_2026-12-27.md`（P5 处理状态注记）、`HANDOFF_LOG.md`、`registry.json` 与 1 篇新任务条目（共 13 篇），手机在线交接页由 `build_html.py` 刷新。`test_09` 追加 manifest 契约检查；仓库单测仍为 **9 项 OK**。

## v2.6.4 — 2026-12-27

- **新增 `AI_HANDOFF/` 多电脑 / 多手机 / 多 AI 交接体系**：面向跨设备与跨模型接手，统一记录「哪个 AI（工具/模型/设备）做了什么、怎么做的、改到哪个 commit、跑了哪些测试、遗留什么」。
  - 核心文档：`README.md`（导航与给新 AI 的启动提示词）、`CURRENT_STATE.md`（当前版本/红线实测/覆盖/最新提交/进行中与下一步）、`PROTOCOL.md`（红线、署名规范、四步登记、两笔提交与并发防冲突、密钥与公开/私有仓边界）、`REPO_MAP.md`（三仓与本地目录映射、生成物清单、8 条易误读事实）、`TEMPLATE.md`。
  - 历史回溯与索引：`HANDOFF_LOG.md` + 机器可读 `registry.json` + `entries/` 12 篇过程记录（覆盖 2026-12-23 ChatGPT 资源清单实测、12-24 另一未署名 AI 并行盛弘股份记录、v2.0～v2.6.3 各版本与高股息 v1.0/v1.1/v1.2 演进；无法考证的 AI/模型如实标 unknown）。
  - 整仓审计报告：`AI_HANDOFF/AUDIT_2026-12-27.md`（基于干净克隆远端 `main@ec47e273` 全树复核的问题与处理清单，含私有仓本地 158 项未同步的风险提示）。
  - 手机可读在线页：新增生成脚本 `AI_HANDOFF/build_html.py` → 输出 `本期交付/AI协作与交接记录.html`（自包含、支持关键词搜索；Pages 自动随 `本期交付/` 部署）。首页 `template.html` 的「延伸页面」加入口链接（遵守首页不直链 `.md` 规则）；`pipeline/run_daily.py` 每日自动刷新该 HTML。
- **打包漏文件补齐与文档修正**：
  - 补入 `pipeline/research-system/config/review_rules.json`（v1.0.0，原样来自 `research-system/config/`，消除 README 与 `build_changes.py`/`build_entry_page.py` 对该文件引用的悬空）。
  - README 修正：季报规则文件写全 `pipeline/research-system/config/` 路径；`research_status` 按实际写为「163 家未研究 / 15 家已入总单，自动流水线不改写」；差异清单相对路径补 `pipeline/` 前缀；`company_cards.json` 字段说明补 risk 派生；补 `v2.1.1` tag 与历史审计底稿路径适用范围说明。
- **测试**：`tests/test_dsm_pipeline.py` 新增 `test_09_ai_handoff_contract`（文件契约、ASCII 文件名、registry / entries / HANDOFF_LOG 一一对应、CURRENT_STATE 含当前规则 JSON 真实版本号、首页交接链接有效且交接 HTML 与 registry 同步、全目录密钥特征扫描）。仓库单测 **9 项 OK**；既有红线与规则 v1.2.0 完全未动。

## v2.6.3 — 2026-12-27

- **公司卡片新增「利息保障 · 减值 · 股份支付 · 52 周回撤」派生区块**（仅研究信息，不进偏好分）：`pipeline/card_system/build_cards.py` 读取 DSM 新缓存 `_fin_cache/income.csv`、`_fin_cache/sbc.csv` 与 metrics 日线（尾 250 根），为 178/178 张卡挂 `income` / `sbc` / `drawdown52` 字段与顶层 `risk_meta`。
  - **EBIT/利息保障**（非金融）：`EBIT = 利润总额 + 利息费用`，利息费用优先 `FE_INTEREST_EXPENSE`、缺失回退 `INTEREST_EXPENSE`，`利息保障 = EBIT ÷ 利息费用`（利息费用 ≤0 或缺失 → —）；金融 10 家不适用。
  - **减值**：`资产减值损失 + 信用减值损失`（损失为正，`*_LOSS` 优先，否则 −`*_INCOME`），另给 `减值/归母`；金融业信用减值即拨备计提照常展示。
  - **股份支付费用**：2025 年报附注抽取（权益+现金结算，负数为冲回），`found` 92 / `none` 84 / `unparsed` 1 / `missing` 1（嘉立创 001232 无 2025 年报）；`unparsed/missing` 显示 — 不记 0。
  - **52 周回撤**：`52周最高/最低 = 日线尾 250 根 high_max/low_min`，`距52周高% = (最新收盘 ÷ 52周最高 − 1)×100`；不足 60 根为 —。线上 metrics 尚未含三列时显示「待 DSM 下一交易日更新」。
  - 覆盖（2026-12-27 快照）：income 178 / EBIT 161 / 减值 178 / SBC 92·84·1·1 / 52 周 0（待下一交易日 metrics 更新）；偏好分权重不变（质量40/估值25/回报15/成长10/季报健康10）。
  - 页面：卡片弹窗在 FCF 区块后新增风险派生 KPI 区块与口径说明，图例追加一行；同步产物 `data/company_cards.json` / `index.html`。
- 数据源侧配套（DSM `daily-stock-metrics`）：`fetch_income.py` 抓取 448/448 码利润表（9,598 行）、`fetch_metrics.py` 新增 52 周三列；静态缓存 `_fin_cache/sbc.csv`（178 家）与契约测试 `test_sbc_contract`（DSM 69 项全过）；仓库单测新增 `test_sbc_contract` 数据契约校验。

## v2.6.2 — 2026-12-27

- **高股息 / 股东回报介入复核规则升级 v1.2.0（新增红旗层与隐含要求回报率，不改阈值）**：参考公开红利安全筛查思路，只新增 7 个待解项 flags，**全部落 B2、不新增 D 否决、不改既有阈值/主锚/排序**（每项均可 `enabled=false` 单独禁用）：
  - `payout_90_100`（2025 分红率 90–100%，13 家，不与 `payout_over_100` 重叠）；`fcf_yield_below_div`（非金融 FCF 收益率 < FY2025 股息率，56 家）；`ocf_below_div_latest`（非金融 2025 单年 OCF ÷ 当年分红 < 1.0，14 家）；`profit_negative`（2025 归母 ≤ 0，0 家）；`leverage_high`（有息负债/归母 >100%，9 家）；`goodwill_high`（商誉/归母 >30%，4 家）；`working_capital_high`（(应收+存货)/营收 >60%，19 家）；金融 10 家不适用后四项与现金流项。
  - 派生列（每行）：`ocf_cover_fy`、`fcf_payout_fy_pct`、`dps_cv_5y`（175 家非空）、`dps_cagr_5y_pct`（138 家）、`net_debt_to_equity_pct`、`g_used_pct`、`implied_return_pct`、`implied_spread_pp`；CSV 头新增 8 列「2025单年OCF覆盖 / 2025FCF派息率% / DPS5年变异系数 / DPS5年CAGR% / 有息负债/归母% / 隐含回报g% / 隐含要求回报率% / 隐含回报-r_req(pp)」。
  - **隐含要求回报率** r = 主锚股息率 ×(1+g) + g，g = 5 年实施 DPS CAGR 截断在 [0, 3%]，强周期 g=0；仅与估值提醒 `r_req%`（105 家）对照给 `implied_spread_pp`；176 家可算、105 家可比、82 家隐含回报率低于要求回报率；**不是目标价**。
  - 判定影响（2026-12-26 快照）：**A 1→0、B1 44→23、B2 91→113、C 13、D 29**；22 家等级变化——600398 海澜之家 A→B2 near（分红率 90.9% 触发 `payout_90_100`），21 家 B1→B2（含双汇发展、华荣股份 2 家 B1 near）；B1 near 6→4（华域汽车 5.98、吉比特 5.81、洪城环境 5.07、中国国贸 5.04）、B1 far 38→19；B2 near 13→16；主锚股息率 ≥6% 仍 12 家（9 家 B2 near、3 家 D）；V1 仍 2 家；新红旗覆盖 82 家（1 个 58 / 2 个 16 / ≥3 个 8），`fcf_yield_below_div` 与 `ocf_below_div_latest` 重叠 14 家。
  - 差异清单：`research-system/docs/高股息规则v1.2-红旗层-差异清单-2026-12-27.md`（汇总对比、22 家等级变动、新红旗逐项名单、阈值敏感度、隐含要求回报率、派生列覆盖与边界）。
  - 页面：图例与口径行追加红旗层说明，弹窗新增 2025 单年 OCF 覆盖 / FCF 派息率、DPS 5 年 CV / CAGR、有息负债/归母、隐含要求回报率（标注「非目标价」）KPI。
- 单测同步：本地 `research-system/tests/test_dividend_review.py`（14 项，新增 `test_07c_red_flags_derived_implied` 覆盖 7 个红旗、派生列、g 截断/强周期 g=0、r_req 对照、金融与无分红边界；105 passed）；仓库 `test_06_dividend_review_contract` 改 v1.2.0（7 tests OK）。

## v2.6.1 — 2026-12-26

- **高股息 / 股东回报介入复核规则升级 v1.1.0（只换 OCF 口径，不改阈值）**：5 年 OCF 覆盖从「净现比 `cfoToNp` × 归母净利润」估算改为 **现金流量表年度实际经营现金流净额 `NETCASH_OPERATE`**（DSM `_fin_cache/cashflow.csv`，年报 12-31，合并口径）；仅某年度缺失才回退估算并记 `ocf_basis = actual / mixed / est`，CSV 新增「OCF口径」列，summary 新增 `ocf_basis` 分布，页面页脚与卡片弹窗显示口径与年报数（168 家全部 actual、5/5 年报）。
  - 判定影响：178 家中仅 **1 家等级变化**——301128 强瑞技术由 D 转 **B2 far**（5 年 OCF 覆盖 0.58→0.65，解除 V1）；V1 否决 3→2（余 688213 思特威 −2.65、301200 大族数控 0.56）；A 1（600398 海澜之家）/ B1 44 / B2 91 / C 13 / D 29；主锚股息率 ≥6% 仍 12 家。
  - 顺带修正：V1 的「5 年 OCF ≤ 0」判断改用未舍入原值，避免四舍五入到 0.1 亿的展示值误触发。
  - 差异清单：`research-system/docs/高股息规则v1.1-实际OCF-差异清单-2026-12-26.md`（汇总对比、等级/V1 变动、阈值跨越、Δ 最大 15 家、抽查与复现）。
- 单测同步：仓库 `test_06_dividend_review_contract` 与本地 `tests/test_dividend_review.py`（新增 actual/mixed/est 覆写与「实际 OCF 改等级」用例）全部通过（仓库 7 / 本地 104）。


## v2.6.0 — 2026-12-26

- **公司卡片接入「FCF 与资产负债」（年报派生，信息增强、不进偏好分）**：`pipeline/card_system/build_cards.py` 读取 DSM 新缓存 `_fin_cache/cashflow.csv` + `balance.csv`，为 178/178 张卡挂 `fcf` / `balance` 字段与顶层 `fcf_meta`。
  - FCF = 经营现金流净额 − 购建长期资产支付的现金（`NETCASH_OPERATE − CONSTRUCT_LONG_ASSET`）；净现金 = 货币资金 −（短借+长借+应付债券+一年内到期）；派生 FCF/营收、FCF/归母、FCF 收益率、capex/营收、近 5 年累计 FCF 与正向年数、净现金/市值、有息负债率、流动比率、商誉/应收/存货相对规模。
  - 金融 10 家（7 银行 + 3 保险，模板 B/I/S）`applicable=false`：FCF、净现金、流动比率不适用置空，只展示 OCF 与总资产/归母净资产/货币资金，不以 0 替代；`FCF>0` 筛选自动排除。
  - 口径覆盖：`fcf_applicable` 168 / `balance_cards` 178 / `fin_cards` 10 / `cf_latest` 与 `bal_latest` 均为 2026-09-30；模板 G 四项有息负债原表全空按 0 计并标 `debt_zero_assumed`（5 家）。近 5 年数据不足标 `short_history`（当前 0 家），缺失显示「—」。
  - 页面：卡片弹窗新增 FCF/资产负债 KPI 区块与口径说明；图例新增一行；筛选新增「FCF>0」（152 家）与「净现金>0」（124 家）。**偏好分权重不变**（质量40/估值25/回报15/成长10/季报健康10，J 仍不进分）。
  - 数据源侧配套：DSM `fetch_cashflow.py` 抓取 178/178 家 8,850 行现金流年报（OCF/capex 0 缺失），`balance.csv` 补齐 4 家北交所（9,537 行、448/448 码）。仓库单测新增 `test_07_fcf_balance_contract`。

## v2.5.0 — 2026-12-26

- **新增「高股息 / 股东回报标的介入复核」**（规则 `dividend_review_rules.json` v1.0.0，纯标准库引擎 `pipeline/research-system/scripts/dividend_review.py`）：对 178 家按固定顺序「资产类型 → 缺项封顶 C → 一票否决 D → 待解项 B2 → 主锚股息率 vs 6%」输出 A/B1/B2/C/D 研究介入等级与条件化观察阈值（主锚 DPS ÷ 6%，不是目标价）。
  - 否决项：V0 无分红、V1 5 年 OCF 覆盖 <0.6、V3 近 5 年中断 ≥2 年或 DPS 削减 ≥50% ≥2 次、V4 季报红且 Q3 累计归母 ≤ −20%、V6 ST；缺项（金融 10 家缺资本数据、记录不足、无 OCF 覆盖、季报红未达 V4）封顶 C；待解项（季报黄、OCF 覆盖 0.6–1.0、分红率 >100%、连续派现 <5 年等）落 B2。
  - 主锚 DPS：非强周期用 2025 年度（中期+年度，实施或已通过）每股分红；强周期 24 家用近 10 年实施分配 DPS 中位数；TTM 与东财「近12月股息率」不作主锚、只记对照列。**J 信号不参与判定**；不输出买卖建议、目标价或仓位，A 也不是买入指令。
  - 2026-12-26 快照：**A 1（海澜之家 600398，主锚 6.13%）/ B1 44（near 6、far 38）/ B2 90（near 13）/ C 13 / D 30**；主锚股息率 ≥6% 共 12 家；否决 V4 20、V1 3、V3 5、V0 3。
  - 产物：`pipeline/research-system/output/dividend_review/高股息介入复核-2026-12-26.{json,csv,md}` + 交互页 `高股息介入观察-2026-12-26.html`（筛选/排序/弹窗原因、等待信号），同步到 `本期交付/`；首页顶部新增「延伸页面」入口。
- **接入每日流水线**：`run_daily.py` 在卡片生成后自动重算高股息复核并同步 `本期交付/`；`daily-delivery.yml` 提交路径新增 `pipeline/research-system/output/dividend_review`；仓库单测新增 `test_06_dividend_review_contract`，并把高股息页面纳入红线/断链扫描。
- **修正**：`summarize` 的 `B1_near/B1_far` 原先把 B2 的 near/far 一并计入（19/115），现只统计 B1（6/38）；`B2_near` 仍单列 13。

## v2.4.1 — 2026-12-26

- **新增「观企偏好分」**：五维百分位加权（质量 40% / 估值 25% / 股东回报 15% / 成长 10% / 季报健康 10%），缺失子项记 50 中性并在卡片标注；**J 信号不计入**。首页默认按偏好分排序，新增「偏好分」列（分数 + 名次）与「偏好分≥70」筛选，卡片弹窗给出总分、名次与五维条形拆解；口径见 `data/company_cards.json` 的 `pref_meta`。仅用于研究复核顺序，不是买卖建议、目标价或收益预测。
- **配色语义修正**：季报三色（绿/黄/红）与 J 信号分离色系（蓝=超卖观察、紫=三周期共振新低、橙=超买、灰=中性/数据不足），页面顶部新增三行图例，不再让「超买标红、超卖标黄」与季报红绿混淆。
- **核心指标解析补齐**：总单「5年ROE最低…%/均值…%」「5年ROE均值…%（区间…）」「5年均ROE …%」三种写法均可解析（14 家补齐，仅剩 4 家只有逐年 ROE 序列的公司按缺失中性计）。

## v2.4.0 — 2026-12-26

- **首页重做为「公司卡片目录」**：一页列出 178 家公司（搜索/筛选/排序），点任一公司打开统一卡片（优势核心指标、近 5/10 年营收与归母、最近 8 季度、分红明细、护城河/首要验证点、季报三色与 KDJ-J）；纯自包含 HTML，去掉 Markdown 混排与 `.md` 直链。
- **推送模式取代轮询**：SM 侧在写好 `DONE` 与基本面缓存后直接 `workflow_dispatch` 推本仓，撤掉本仓 4 档 cron 轮询。
- **财务历史接入**：从 DSM `_fin_cache/fundamentals.csv` / `dividends.csv` 汇总真实 5/10 年财报与分红序列；德业附完整深研档案摘要（草稿）。

## v2.3.0 — 2026-12-26

- **GitHub Pages 在线交付**：开启 Pages（workflow 部署），入口页与本期交付可直接在线交互使用。
- **价格源改为 daily-stock-metrics（DSM）**：178 家总单全部进入 DSM 观察池（`curated: true` 永不淘汰），其中缺失的 65 家已补齐并合并进 2026-12-25 归档；北交所 920 段在 DSM 内新增 `bj` 代码映射与新浪日 K 兜底（已在 GitHub Actions 云端实测通过）。
- **自包含每日自动更新**：新增 `pipeline/`（纯标准库）与 `.github/workflows/daily-delivery.yml`（多档 schedule 兜底 + 手动触发 + 幂等防重 + deploy-pages 三次重试）。
- **体验升级**：入口页新增数据新鲜度横幅（异常/拉取失败挂琥珀色警告）、「较上一交易日 J 信号变化」摘要与 Top 5 可直接勾选待办（与变化页 localStorage 同步），估值提醒标注估值快照日期；价格层看板新增「较昨日」列、新入/脱离超卖筛选、紧凑视图与当前筛选 CSV 导出。



## v2.2（2026-12-26）· 观企 · 本季度（季度化交付）



- 仓库工作树替换为「一个入口页 + 一页 README + 本期交付/」：财报层季报三色 + 价格层 KDJ-J 极简版（月线/周线红黄绿已撤）+ 估值提醒 2.2 + 研究队列 205 张 + 本季变化与待办清单。

- 季度更新改为配置驱动（`config/periods.json`），一条命令刷新当期交付；待办勾选仅存本机浏览器，不写证据台账。

- 冻结红线：证据台账 10 条、`verified=0`、人工签认 0；不含买卖建议与目标价。

- v2.1.1 及此前全部版本完整保留在 git 历史与 tag `v2.1.1`，可随时恢复。



## v2.1.1（2026-12-24）



- 详见 git tag `v2.1.1` 与历史提交 `f95f65a`。

