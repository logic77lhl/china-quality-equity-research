# 首页延伸入口移至顶部 + 样板页导航（v2.7.5）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20270102-extlinks-top-nav-v275` |
| 起止时间 | 2027-01-02 13:21 ～ 13:45（北京时间，未精确到秒） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy |
| 模型（`model`） | GLM-5.3-Flash |
| 设备标签 / 环境（`device_label` / `os_env`） | PC-Windows-WorkBuddy / Windows（git 直连不通，推送走 gh api），Python 3.13 |
| 证据依据（`evidence_basis`） | 本次会话亲自操作：本地编辑、unittest 实跑、gh api 推送与线上验收 |
| 涉及仓库 | china-quality-equity-research（Public） |
| 任务状态 | 已完成并上线 |
| 关联前序记录 | `20270102-sample-cases-amex-moutai-v274` |

## 1. 用户原始意图与指令要点
- 用户：页面主体都可以了，但「位于底部的」延伸页面入口不方便——即首页 extlinks 行位于 178 行表格之后，要滚到底才能看到。

## 2. 动手前发现 / 问题诊断
- extlinks 行在 template.html 与生成的 index.html 中位于 tablebox 之后、disclaimer 之前；上移为纯结构改动，不涉数据。

## 3. 具体怎么做的
- template.html：extlinks 行剪切后插入 `</header>` 与搜索栏 `.bar` 之间（脚本断言唯一匹配后移动，防止重复/丢失）。
- index.html：以远端最新 main 版本为底做同一结构变换（吸取 v2.7.3 竞态教训）。
- 样板案例页：页首加「返回目录 + 四案例锚点」，四个案例 h2 加 id；底部返回链接保留。
- CHANGELOG v2.7.5；本次为纯展示结构调整，未动任何规则与数据。

## 4. 改了哪些文件
- `pipeline/card_system/template.html`、`index.html`（extlinks 上移）
- `本期交付/样板案例-可口可乐与苹果.html`（页首导航与锚点）
- `CHANGELOG.md`、`AI_HANDOFF/entries/2027-01-02_workbuddy-glm53_extlinks-top-nav-v275.md`、`registry.json`、`HANDOFF_LOG.md`、`CURRENT_STATE.md`、`本期交付/AI协作与交接记录.html`

## 5. 测试与验证
- `python AI_HANDOFF/build_html.py`：实跑成功；`python -m unittest discover -s tests`：15 项 OK（本机实跑）。
- 红线核对：未触碰台账/规则/偏好分；无禁用词；无密钥。

## 6. 提交、工作流与线上验收
- gh api 两笔提交，业务 `00d85c8cae`，基线取远端最新 main；手动 dispatch daily-delivery.yml 后线上验收：首页 extlinks 出现在页面顶部（HTML 源码中先于搜索栏）、样板页锚点可跳转。

## 7. 遗留问题、风险与建议的下一步
- 若未来想让入口在滚动时始终可见，可考虑 sticky 导航；本次保持最小改动。
