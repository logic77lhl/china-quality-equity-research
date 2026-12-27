# <一句话任务标题>

> 文件名建议：`YYYY-MM-DD_<ai-tool>-<model-short>_<slug>.md`（全 ASCII），复制本模板到 `entries/` 后填写。

| 字段 | 内容 |
|---|---|
| 记录 ID | `YYYYMMDD-slug`（唯一，填进 `registry.json` 的 `id`） |
| 起止时间 | YYYY-MM-DD HH:MM ～ YYYY-MM-DD HH:MM（注明时区，建议北京时间） |
| AI 工具 / 客户端（`ai_tool`） | 如 WorkBuddy / Claude Code / OpenCode / ChatGPT（不确定写 unknown） |
| 模型（`model`） | 如 Kimi-K3.2-Flash / Claude Sonnet 4.5；界面未显示就写「未显示/unknown」，不要猜 |
| 设备标签 / 环境（`device_label` / `os_env`） | 如 PC-Windows-主机 / Windows + Python venv；不要写私密路径或序列号 |
| 证据依据（`evidence_basis`） | 本次亲自操作 / 依据某日志与 commit 回填 |
| 涉及仓库 | china-quality-equity-research / daily-stock-metrics / guanqi-research（私有） |
| 任务状态 | 已完成并上线 / 已完成未推送 / 部分完成 / 仅方案与测算 |
| 关联前序记录 | 相关 entry 的 ID（没有写「无」） |

## 1. 用户原始意图与指令要点
- 用户怎么说的（可摘录关键原话）：
- 明确禁止或冻结的边界（用户特别强调了什么）：

## 2. 动手前发现 / 问题诊断
- 接手时的状态（commit、线上表现、既有数据）：
- 关键约束与为什么选这个方案：

## 3. 具体怎么做的（方法、参数、口径，让别人能复现）
- 数据来源与抓取/抽取方法（接口名、字段名、窗口、单位换算、公式）：
- 算法 / 规则 / 阈值（若改了规则，写清旧值 → 新值与版本号）：
- 做过的关键取舍、试错与放弃的方案（例如正则 v5→v7 哪步为什么改）：

## 4. 改了哪些文件（按仓库列全路径）
- `仓库名`：
  - `路径/文件.py`：改了什么
- 哪些只是本地临时探针 / 已归档未入库：

## 5. 测试与验证（必须写真实结果，没跑就写没跑）
- 执行命令与结果（如 `python -m unittest discover -s tests -v` → N 项 OK；`pytest` → N passed；`node --check`）：
- 抽样核对的金样例（股票代码 + 期望值）：
- 红线核对（台账 10 条 verified 0 / 无签认文件 / 偏好权重 / J 不进分 / 高股息分布 / 禁用词）：

## 6. 提交、工作流与线上验收
- 业务 commit SHA（含仓库名）：
- handoff commit SHA（若分开提交）：
- GitHub Actions workflow / run ID / URL 与结果：
- 线上 URL 与验收结果（HTTP 状态、抽查字段/字节数，注明是否绕过了 CDN 缓存）：

## 7. 遗留问题、风险与建议的下一步
- 还没做完或等外部条件的事项（谁触发、什么时候触发、预期看到什么）：
- 对其他设备的提醒（换电脑后缺什么本地文件/环境）：
- 回滚方法（ revert 哪个 commit / 禁用哪个配置开关）：
