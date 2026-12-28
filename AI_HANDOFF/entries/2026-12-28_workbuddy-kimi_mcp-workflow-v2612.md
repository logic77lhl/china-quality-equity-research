# 交接记录：4 个 MCP 接入工作流落地与自动日更闭环（v2.6.12）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261228-mcp-workflow` |
| 时间 | 2026-12-28 08:37 ～ 09:10（北京时间） |
| 工具 / 模型 | WorkBuddy / Kimi-K3.2-Flash |
| 设备标签 | PC-Windows-WorkBuddy |
| 涉及仓库 | `china-quality-equity-research`（Public：脚本、数据索引、模板、CI、简报页、交接规范） |

## 1. 用户指令

- 用户接入 4 个 MCP（GitHub、腾讯自选股、通达信、智能体邮箱）并问「对我们现在的工作流有什么帮助么」；我先做了只读探测与评估汇报，用户随后指示「全力去做」。

## 2. MCP 实测关键事实（供后续所有 AI 复用，避免重复踩坑）

1. **GitHub MCP**：`get_me` / `list_commits` 秒回（`login=logic77lhl`），不受本机 git TLS 与 raw 超时影响；有 `get_file_contents` / `create_or_update_file` / `push_files`（适合手机/换机 AI 免 clone 读写），**但工具列表不含 workflow dispatch / run 查询**，触发与看 CI 仍需 `gh workflow run` / `gh run watch`（或 `gh api`）。
2. **腾讯自选股（westock）**：
   - `data_quote(codes=...)` 批量行情正常，含北交所（`bj920138`）；返回含 52 周高低、PE TTM、股息率等。
   - `data_technical(group='kdj', codes=...)` 支持批量；对 178 家全量 6 批拉取与卡片日 J 对账：**177/178 偏差 ≤0.01**（其中 4 只差 0.01 舍入），唯一例外北交所 `920138` 差 1.66。**注意接口对仅 92 根的新股也给出 J=-8.02，卡片仍按 `min_bars=120` 显示「数据不足」。**
   - `data_kline` 单码 `limit=3000` 实际只回 **250 根**，且 `nodes` **倒序（最新在前）**；长历史需按 `start`/`end` 分段拼接。因此 10 年 K 线主力仍用已落地的单股文件（新浪前复权），CI 自动刷新走 Python 直连 HTTP 脚本（GitHub Actions 云端调不到本机授权的 MCP 连接器！）。
   - 自选写接口坑：`portfolio_watchlist_remove` 忽略 `group_id`，把股票移入「待删除」分组（非物理删除），且不清自定义组成员；`portfolio_watchlist(group=...)` 按成员列表过滤。导致本次分组调整如下（已回读确认）：
     - `group_id=9` 已重命名为 **「观企全部卡片」**：包含全部 **178** 家卡片公司；
     - `group_id=10` 为 **「观企季报核查」**：含全部 **21** 只季报红灯股 + `sh600519` 茅台、`sz300450` 先导智能 **2 只对照股**（共 23 只；如用户想精确到 21 只，可在自选股 App 内手动把这两只从该组移出）；
     - 因移动测试产生了一个「待删除」分组（group_id=11，15 条记录，非物理删除），用户可在自选股 App 里一键清空「待删除」分组即可彻底清理。
3. **通达信（tdx）**：`tdx_kline` 支持日线前复权（`period='4'`, `tqFlag='1'`）、北交所 `setcode='2'`、分页 `startxh`；`wenda_notice_query` 返回官方交易所 PDF 链接与摘要，但**耗时约 22 秒且日期过滤不严（传 bdate 后仍回更早公告）**，只适合单家按需核查并本地二次过滤。候选卡片含「预测目标价」，按红线**不接、不渲染**。
4. **智能体邮箱（agent-mail）**：主地址 `tuka9202@agent.qq.com`，scope 含读/写/删；限额 10 req/min、200 req/hr、**每日发信 50 封**，附件 ≤20MB，支持 HTML。发信默认需确认（`CONFIRMATION_REQUIRED` + token）。

## 3. 本次落地内容

1. **CI 自动日更 K 线与公告**（`.github/workflows/daily-delivery.yml`）：
   - 新增刷新步骤在 `run_daily.py` 之后、`unittest` 之前运行：`fetch_price_kline.py`（已重构为集中落盘、单家失败沿用旧文件、新日期比旧文件更旧则拒绝覆盖、整体覆盖 <170 返回非零并由 CI `git checkout` 回滚）、`fetch_notices.py`（同样失败回滚），再运行 `build_brief.py`；
   - `git add` 与 Pages `_site` 装配同步加入 `data/kline/`、`data/price_kline.json`、`data/notices.json`。
   - 说明：GitHub Actions 云端不能直接调用用户本机 OAuth 的 MCP，因此 CI 内用 Python 直连公开 HTTP 源（新浪+qfq.js 前复权、东财公告索引）；MCP 作为本机/交互会话的核验与备用通道。
2. **「要验证的事」升级**（`template.html` + `fetch_notices.py`）：
   - 新增 `data/notices.json`（schema 1.0，178/178 有公告、1424 条索引，约 329KB），页面打开该标签时才按需 `fetch`；
   - 展示首要验证点 + 「复制 AI 核查指令」按钮（复制含公司上下文、已知公告与 MCP 纪律提示词，禁止目标价/买卖建议、不自动改证据台账）+ 最近 6 条公告（分类标签、日期、标题；点击 `window.open` 打开公开详情页；链接写法兼容 `test_04` 静态链接检查）+ 原有最近季度与档案。
3. **每日复核简报页**（`build_brief.py` → `本期交付/每日复核简报.html`，首页「延伸页面」新增入口）：
   - 季报层与价格层分开统计；价格偏冷（偏低/新低）按日 J 升序列前 30（本期偏低 68、新低 0、信号变化 48）；「距高点」从近 250 根日 K 高点自算补齐；季报需核查 21 家附触发项与前 2 条公告线索；不写墙钟时间保证幂等。
4. **规范与测试**：`AI_HANDOFF/PROTOCOL.md` 新增第 7 节 MCP 规范；`README.md`、`CURRENT_STATE.md`、`CHANGELOG.md` 同步至 v2.6.12；新增 `test_13` 契约测试，共 **13 项全过**；内联 JS `new Function` 检查通过；本地 HTTP 服务 + Chrome headless 对「要验证的事」、桌面/手机简报页截图核对正常（修复了 `test_04` 对 JS 模板 `href` 的误报和简报「距高点」空值）。

## 4. 边界与未做事项（如实说明）

- 未改偏好权重（40/25/15/10/10）、J 不进分、价格规则 v2.0.0、高股息规则 v1.2.0、178 卡数量与 10 行 `verified=0` 证据台账；公告索引与 MCP 行情不进正式证据台账、不入 PDF 原文。
- 未设任何微证券价位提醒（需要具体价位，避免推送骚扰）。
- 邮件通道尚未向外部邮箱发信：用户尚未提供个人收件邮箱，且工具默认要求逐次确认。

## 5. 提交、工作流与线上验收

- 公开仓业务与交接登记提交：`25893f2c80d5f10ed7a37a74116245feebd215d0`（17 个文件）；本节回填提交为随后的 `docs(handoff)`。
- GitHub Actions `daily-delivery.yml`：手动 dispatch run **`52197593192`**（head `25893f2c`）耗时 **2m44s 全绿成功**。
  - 云端实测日志：`fetch_price_kline.py` 在 GitHub runner 上成功抓取 **178/178**（`sina_qfq=178`、`median_bars=2700`），`fetch_notices.py` **178/178**（`fresh_today=178`、1424 条），`build_brief.py` 生成 27,204 bytes，CI 内 `Ran 13 tests OK`，提交阶段输出「内容无变化（同一交易日幂等），跳过提交」，**无 CI 额外提交**。
- 线上验收（2026-12-28 实测 HTTP 200）：
  - 首页 200 / **1,082,499 bytes**（含 `data-copy-ai`、`noticeHtml`、简报入口）；
  - `data/notices.json` 200（178/178 覆盖，1424 条索引）；
  - `本期交付/每日复核简报.html` 200（27,204 bytes，含「分开看，不合成一个分数」）；
  - 交接页 200（`ENTRY_COUNT = 20`，含 `20261228-mcp-workflow`）。
- 邮箱通道自测：调用 `agent-mail SendMessage`（收件人与发件人均为 `tuka9202@agent.qq.com` 自测）按服务安全策略返回 `42801 CONFIRMATION_REQUIRED`（`operation_summary`: from `tuka9202@agent.qq.com` → to `tuka9202@agent.qq.com`，主题「观企 · 每日复核简报（邮箱通道自测）」），按规则**未未经用户确认自动重发**，留待用户确认或提供常用邮箱后发送。
