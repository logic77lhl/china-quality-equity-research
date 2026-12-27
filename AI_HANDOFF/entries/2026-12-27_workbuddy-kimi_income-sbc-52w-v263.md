# 卡片接入 EBIT/利息保障、减值、SBC（股份支付）与 52 周回撤（v2.6.3）+ CI 补漏（2e84283）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261227-income-sbc-52w` |
| 起止时间 | 2026-12-27（北京时间，主体至 09:15 上线，09:35 前后完成收尾检查与 CI 补丁） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | **Kimi-K3.2-Flash**（本助手确认身份；摘要压缩前同一会话早期模型未逐段区分，整体按 WorkBuddy / Kimi 会话记录） |
| 设备标签 / 环境（`device_label` / `os_env`） | 原工作机 `PC-Windows-WorkBuddy` / Windows + `./.venv/Scripts/python.exe`（pymupdf/pandas/pytest/requests） |
| 证据依据 | 本次会话实际操作与摘要上下文；commits 与 workflow run 记录；本机 memory `2026-12-26.md` 续10 |
| 涉及仓库 | `logic77lhl/daily-stock-metrics`（Public）与 `logic77lhl/china-quality-equity-research`（Public） |
| 任务状态 | 已完成并上线；52 周线上数据等下一交易日（2026-12-28）自动落列 |
| 关联前序记录 | `20261226-fcf-ocf-v110`、`20261226-dividend-v100` |

## 1. 用户原始指令与冻结边界
- 用户指令：「继续做 EBIT/利息保障、SBC、资产减值、52周回撤」。
- 冻结边界：新指标**只做派生展示**，不进偏好分（权重 40/25/15/10/10 不变）、不改高股息 v1.2.0 分布；缺失不当 0；金融不适用项明确标不适用；不输出买卖建议与目标价。

## 2. 数据源侧（DSM）怎么做的
### income（利润表年报，`fetch_income.py` + `_fin_cache/income.csv`）
- 东财 `RPT_F10_FINANCE_{G,B,I,S}INCOME` 模板按 G→B→I→S 探测；抓 9 个字段（`OPERATE_PROFIT`、`TOTAL_PROFIT`、`FINANCE_EXPENSE`、`INTEREST_EXPENSE`、`FE_INTEREST_EXPENSE`、资产/信用减值的 `*_LOSS` 与 `*_INCOME`）。`income.csv` 共 **448/448 码、9,598 行、约 669KB**；`--refresh` 接入 `run_all.py` 第 3 组（同组串行写 `_fin_cache`，无事可做 0 请求，非 CRITICAL 步骤失败不阻塞部署）。
- 减值单位约定：东财同一笔减值只填一套——`*_LOSS` 损失为正 / `*_INCOME` 收益为正（损失时为负）。观企 `_impairment_part(loss, income)` = `loss` 优先，否则 `-income`；`减值 = 资产减值 + 信用减值`（损失为正）。
- EBIT 口径（非金融）：`EBIT = TOTAL_PROFIT + 利息费用`，利息费用优先 `FE_INTEREST_EXPENSE`（财务费用—利息费用），缺失回退 `INTEREST_EXPENSE`；`利息保障 = EBIT ÷ 利息费用`（利息 ≤0 或缺失 → None）。`is_fin` 取 `balance.is_fin`（10 家）。

### 52 周回撤（`fetch_metrics.py`）
- 新增 `drawdown_52w(df, window=250, min_bars=60)`：返回 `(窗口内 high 最大值, low 最小值, (最新 close ÷ high_max − 1)×100)`；不足 60 根日线全 None。`FIELDS` 末尾追加 `"52周最高","52周最低","距52周高%"`，`_process_one` 在 `len(daily_df)>=2` 分支调用。
- 实测预演（直接抓 800 根日线尾窗口计算，结果存本地 `_archive/2026-12-27-wrapup/_preview_52w.json`）：178/178 可算，距 52 周高中位数 **-24.57%**、最小 -80.88%、最大 -0.15%，回撤超 30% 72 家、超 20% 98 家、超 10% 122 家。

### SBC（`sbc.csv`）——从 39 个 unparsed 收敛到只剩 1 个的 v5→v7 抽取
- 来源：2025 年报 PDF 文本（`pymupdf` 提取，本地 `_sbc_txt/` 180 份），一次性正则抽取附注「股份支付」段落，固化为**静态缓存 `_fin_cache/sbc.csv`**（不随每日 CI 重算，列 `code,fiscal_year,status,sbc_yuan,source,confidence`）。最终 **found 92 / none 84 / unparsed 1 / missing 1**，found 合计约 **119.77 亿元**。
- 命中模式（`source`）与典型样例：
  - `note_table` 附注表格合计行（如 002594 比亚迪 9.12 亿）；
  - `note_table_s` 两列（权益+现金结算）同时有值且表头校验通过时相加（如 002050 三花智控 `92,630,877.34 + 7,170,580.00 = 99,801,457.34` = 0.998 亿）；
  - `note_total_2` 单行「以权益结算的股份支付确认的费用总额」（如 000651 格力电器 14.60 亿）；
  - `note_row` 无合计行取人员行（如 601899 紫金矿业管理人员行 2.26 亿）；
  - `sentence_unit` 正文「确认的费用总额/费用摊销为」紧跟单位词（如 000333 美的 8.73 亿、300760 迈瑞 0.05 亿）；
  - `cash_settled` 现金结算股份支付人工成本（601728 中国电信 9.475 亿）；
  - `expense_lines` 兜底：费用明细表「股份支付费用 XX」行去重相加（002555 三七互娱 **-1.19 亿**，confidence 标 `medium`；其余 found 均为 `high`）。
- 单位换算（元）：紧跟数字的单位词 > 局部单位声明 > 文档级强声明（「报表的单位为/金额单位为/以 X 为单位/货币单位为」）> 页眉独立行「人民币 X」（`U_STAND`）> 前 800 字符首个声明；支持元/千元/万元/百万元/亿元。
- **负号是 v7 的关键修复**：早期 `合计` 后正则没写 `-?`，把 300750 宁德时代等 4 家负值跳过读到下一行 `39,738` 万；加 `-?` 后正确抽到 300750 **-0.825 亿**（卡片显示 -0.83 亿）、300628 -0.068 亿、603605 -0.072 亿、002847 -0.216 亿（负数=冲回，如实保留）。
- 防错细节：合计数字循环遇到「、．」截断并剔除尾部「5」等章节编号（防「5、其他」章节号混成数字）；多列表格若 2025 列空只出现 2024 值则跳过；`note_total_2` 存在时优先于其他句子源，防 000651 14.597 vs 14.462 冲突。
- `none`（`sbc_yuan=0`，年报明确无/不适用）的细分原因（`source`）：`impact_na`（扣除股份支付影响后净利润…不适用，如 601088 中国神华、600519 贵州茅台）、`note_na`（「十五、股份支付：不适用」，如 601100/600886）、`section_na`（整节不适用，如 600398）、`note_zero`、`disclosed_zero`（明确 0.00，如 300012 华测、003006 百亚）、`no_plan`（报告期无股权激励计划）、`grant_after_period`（301128 首次授予日 2026-01-16）、`no_mention`（6 家银行及 601628/601601/600938 等无「股份支付」字样）、`no_sbc_disclosure`（601319、000858、002648、600036 等）。分类顺序上 `impact_na` 放在确认有「股份支付」章节之后判定，避免误吞 000333/000651 等真 found。
- 剩下的 2 家非 found/none：**`920982` 锦波生物 = `unparsed`（`plan_no_amount`，只披露激励计划未披露本期费用金额）**；**`001232` 嘉立创 = `missing`（2026 年上市，无 2025 年报）**。unparsed/missing 的 `sbc_yuan` 留空（观企显示 — 或「未识别」），**不当 0**。
- 难下载的两家 PDF 手工补：`601088`（`art_code=AN202603301820880234`）与 `600036`（`AN202603271820811738`）因公告标题带公司名前缀没命中自动筛选，用东财公告 API 查列表拿 `art_code` 下载 PDF 补文本。

## 3. 观企侧改动（commit `7594a7f9`）
- `pipeline/card_system/build_cards.py`：新增 `_dsm_csv_opt`（可选缓存拉不到不阻塞构建）、`_impairment_part`、`attach_income_risk`，卡片挂 `income`、`sbc`、`drawdown52`（从 metrics CSV 读 `52周最高/52周最低/距52周高%`），顶层 `risk_meta`（公式、金融说明、boundary、coverage）。
- `pipeline/card_system/template.html`：新增 `riskHtml(c)` 插在 `fcfHtml(c)` 后（注意函数内引用外层 `D.risk_meta` 和 `esc`）；SBC 四态文案区分（found 附注抽取·负数冲回 / none 不适用记 0 / unparsed 未识别显示 — / missing 缺 2025 年报）；52 周 `available=false` 时注「52周回撤：最新 metrics 尚未含 52 周列（待 DSM 下一交易日更新）」；顶部图例加一行。
- `risk_meta.coverage`（上线时实测）：`{income_cards:178, ebit_cards:161, impairment_cards:178, sbc_found:92, sbc_none:84, sbc_unparsed:1, sbc_missing:1, drawdown52_cards:0}`。
  - EBIT 161 = 178 − 金融 10 − 非金融利息缺失/≤0 共 7 家（缺失：300033/002690/002884/688692/600066；利息为负：601138 工业富联 -33.36 亿、603092 德力佳 -0.02 亿）。
- 测试：新增 `test_08_income_sbc_risk_contract`（金样例 + 四态契约 + 与年报归母净利比率一致性 + 偏好权重不变 + 禁用词）。仓库 unittest **8 OK**；本地 `research-system` pytest **105 passed**。`node --check` 与 `riskHtml` smoke（含模拟 52 周有值渲染 `-24.35%`）均通过。
- 文档：仓库 README 数据源/卡片流程/新增风险派生小节、CHANGELOG **v2.6.3**。

## 4. 提交、工作流与线上验收
- DSM：
  - `6d4f372`（income + 52 周）与 `baca1ff`（sbc.csv + `test_sbc_contract`，DSM 测试 **69 项通过**，README/PLAYBOOK）均已 git push。
  - 收尾时发现 `daily.yml` 的 Regression tests 步骤**没包含 `tests/test_fundamentals.py`**（新契约测试不会进 CI），已补上并推 **`2e84283`**（同时把 CI 原有 **10 个**测试脚本在本地跑过均 rc=0；加 `test_fundamentals.py` 后 CI 回归步骤共 **11 个**脚本）。本地测试曾把 `_fin_cache/_seen.txt` 的 `M` 日期标记改小，已 `git checkout` 还原未提交。
- 观企：`_gh_push_files.py` 推 7 文件，`9bef08b0 → 7594a7f9`；手动 dispatch `daily-delivery.yml` run **`52036720682`** success → CI 自动提交 **`ec47e273`**。
- 线上验收（带时间戳防 CDN 缓存）：`data/company_cards.json` 200（897,398 bytes，`risk_meta.coverage` 与上面一致；000333 保障 25.0/减值 15.12/SBC 8.73；600036 cover None/减值 395.86/SBC none 0）；`index.html` 200，含 `riskHtml`、「利息保障 · 减值 · 股份支付 · 52周回撤」、「待 DSM 下一交易日更新」。（注：Pages 下载的 HTML 字节数与 git blob 不完全相同，可能与服务端传输处理有关，以内容关键字和 JSON 数据为准。）

## 5. 遗留事项与回滚
- **等 2026-12-28（周一）DSM 16:35 自动采集**：产出 `metrics_2026-12-28.csv` 后自动 dispatch 观企，`drawdown52_cards` 应从 0 变为约 178，`available=true`，「待更新」提示自动消失。需在周二做一次线上确认（未做的话新 AI 可接这项）。
- 高股息 v1.3.0 候选红旗（利息保障阈值、52 周回撤价值陷阱、减值/归母、SBC/归母）**未实施**，若要加须按 PROTOCOL 升规则版本出差异清单。
- 回滚：观企卡片派生只需 revert `7594a7f9`（不影响 v1.2.0 规则与高股息产物）；DSM `income.csv`/`sbc.csv` 为附加文件，不影响原 metrics 主链路。
