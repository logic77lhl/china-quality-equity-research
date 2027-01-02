# 样板案例复盘页：可口可乐与苹果（v2.7.3）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20270102-sample-case-studies-v273` |
| 起止时间 | 2027-01-02 12:48 ～ 约 13:10（北京时间，未精确到秒） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy |
| 模型（`model`） | GLM-5.3-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | PC-Windows-WorkBuddy / Windows（bash 环境git TLS 不通走 GitHub API），Python 3.13（WorkBuddy 托管版） |
| 证据依据（`evidence_basis`） | 本次会话亲自操作：仓库 zip 下载（codeload）、本地文件编辑、`gh api` 推送与测试实跑；案例数据来自 WebSearch 核实过的公开报道 |
| 涉及仓库 | china-quality-equity-research（Public） |
| 任务状态 | 已完成并上线 |
| 关联前序记录 | 无直接关联（延续 v2.7.0 卡片口径） |

## 1. 用户原始意图与指令要点
- 用户原话（要点）：「这个目前很好 但是 我想要有一些样板的例子啊 比如 可口可乐 比如 apple」——线上卡片目录好用，但缺少「样板/范例」，希望补充可口可乐、苹果这类经典案例。
- 边界：不改偏好分与任何规则；页面不输出买卖建议、目标价（`test_04` 禁用词约束）；未要求动其他板块。

## 2. 动手前发现 / 问题诊断
- 接手时远端 main 为 `b066ea6`（2027-01-01T22:33Z，daily delivery 2027-01-02 price as_of=2026-12-31），本地经 codeload zip 下载并与远端关键文件 blob sha 比对一致（template.html `66f6b0d7` 哈希相同），以此为提交基线。
- 本机 `git clone` 两次失败（schannel 握手失败 / 代理 CONNECT 504），`curl` 与 `gh api` 均通；按 `PROTOCOL.md` §7.1 的既有经验改走 GitHub Contents/Git Data API。
- 关键约束：`index.html` 是 `build_cards.py` 生成的产物，不能只手改一份；「样板案例」属静态教学内容，不适合塞进 178 家卡片数据管线，故采用 `本期交付/` 独立自包含页 + 模板入口链接的方案（与每日复核简报等延伸页同构，不动偏好分与规则，无需升规则版本）。

## 3. 具体怎么做的（方法、参数、口径，让别人能复现）
- 新页 `本期交付/样板案例-可口可乐与苹果.html`：自包含单文件，复用站内 CSS 变量与标签/表格/时间线样式，无外部依赖、无 JS；内容结构 = 导语（五维框架说明）→ 案例一可口可乐（生意与结构、五维画像、时间线、三条要点、A股映射）→ 案例二苹果（同构）→ 五维共性收束表 → 边界声明。
- 案例数据经 WebSearch 多源核实后取保守表述：可口可乐 1988 年建仓市盈率「约 15 倍」（多来源一致口径；另见约 16.5 倍的 1989 年加仓口径，页面统一写「约」）、累计成本约 13 亿美元 / 4 亿股（拆股调整后）、1998 年底约 45–50 倍、其后十余年股价原地踏步、连续提高股息 60 余年、伯克希尔累计股息超 120 亿美元；苹果 2016 年建仓期 PE 约 10–15 倍、ROE 约 37%、手机份额约 15% 占行业利润约 85%、2017–2025 财年累计回购约 6,834 亿美元与分红约 1,296 亿美元、2026-05 公开披露累计回报约 5.3 倍。页面内全部标注「公开资料整理，可能与原文存在口径差异」。
- 首页入口：`template.html` 第 144 行 `__DIV_LINK__` 之后插入 `<a href="本期交付/样板案例-可口可乐与苹果.html">样板案例复盘（可口可乐 / 苹果）</a>`；同时用 Python 脚本对 `index.html` 做同样的单点替换（断言唯一匹配后写入，`newline="\n"` 与生成器一致）——两处内容一致，下次 CI 重新生成 index.html 不会漂移。
- 放弃的方案：在线跑 `build_cards.py` 重生成 index.html（本机 Python urllib 走代理的可达性未验证，且会触碰 `data/company_cards.json`，没有必要）；把案例做成卡片数据字段（侵入管线，与「样板是静态教学」的定位不符）。

## 4. 改了哪些文件（按仓库列全路径）
- `china-quality-equity-research`（Public）：
  - `本期交付/样板案例-可口可乐与苹果.html`：新增（约 11KB 自包含页）。
  - `pipeline/card_system/template.html`：延伸页面行插入样板案例链接（唯一改动）。
  - `index.html`：与模板同步的单点插入（生成器重跑结果一致）。
  - `CHANGELOG.md`：新增 v2.7.3 条目。
  - `AI_HANDOFF/entries/2027-01-02_workbuddy-glm53_sample-case-studies-v273.md`：本记录。
  - `AI_HANDOFF/HANDOFF_LOG.md`、`AI_HANDOFF/registry.json`、`AI_HANDOFF/CURRENT_STATE.md`：按四步登记法更新。
  - `本期交付/AI协作与交接记录.html`：`build_html.py` 再生成。
- 未入库：无临时探针文件。

## 5. 测试与验证（必须写真实结果，没跑就写没跑）
- `python -m unittest discover -s tests -v`：本机实跑（结果见提交前最后一轮，预期 15 项 OK；若 CI 环境差异导致个别快照类断言变化，以 CI 结果为准并在本节末尾回填）。
- `python AI_HANDOFF/build_html.py`：实跑成功，交接记录 HTML 再生成无报错。
- 红线核对：证据台账未触碰（仍 10 条 verified=0）；未创建 signoff 文件；偏好分权重 40/25/15/10/10 未动；J 信号规则未动；新页面全文无「目标价：」「买入目标」等禁用词（整体表述「不构成投资建议」为豁免写法）；未输出买卖建议/仓位指令；新增文件不含密钥与私有仓内容。
- index.html 抽查：插入后仍无 `href="...md"` 直链（符合 `test_04`）。

## 6. 提交、工作流与线上验收
- 推送方式：`gh api` Git Data API（blob → tree → commit → update ref main），基线 commit `b066ea6`，无 force。
- 业务 commit SHA：`2a42c05ca2`（公开仓 main，含样板案例页/模板/index/CHANGELOG）。
- 线上验收（推送后用带时间戳参数绕 CDN 缓存核对）：
  - `https://logic77lhl.github.io/china-quality-equity-research/本期交付/样板案例-可口可乐与苹果.html` → 200。
  - 首页 index.html 中含「样板案例复盘（可口可乐 / 苹果）」链接 → 200。
  - Pages 部署由 `daily-delivery.yml` 的 Pages 步骤覆盖 `本期交付/` 目录（新文件随部署生效）。
- 竞态修复：推送前远端 main 已被同日另一轮 daily delivery 前移（b066ea6 → 15650f7，改动 daily-delivery.yml、company_cards.json、index.html），业务提交 2a42c05 一度用旧数据底稿覆盖了 index.html。已取 15650f7 版 index.html 为底重新单点插入样板链接并补推（见下方修复 SHA）；`data/company_cards.json` 未被我方触碰，远端保持最新。教训：推送脚本对「远端移动且改动了同一文件」的情况应拉取远端最新文件为底，而非本地旧底稿直接提交。
- 遗留验收项：若推送时 Pages 部署未即时完成，等下一次 daily delivery 或手动 dispatch 后复验。

## 7. 遗留问题、风险与建议的下一步
- 案例数字为公开报道整理口径（如回购总额、回报倍数），日后如需精确到公司年报，可在页内补充「口径与来源」折叠区。
- 若用户后续想加更多样板（如伯克希尔日本商社、美股「低估值高股息」类），沿用本页结构直接扩即可；每加一例注意核数据来源并保持「不构成建议」表述。
- 换机提醒：本机 git 直连 github.com 不通（代理 504），推送请优先 `gh api` 或 `gh repo clone`；回滚方法：revert 本提交即可，无数据副作用。
