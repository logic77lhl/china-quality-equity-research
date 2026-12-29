# 安全策略

## 报告漏洞

请不要公开开 issue。请通过本仓库 **Security → Report a vulnerability** 提交私密报告（GitHub Security Advisory），
或直接联系仓库所有者（GitHub 主页）。收到后会尽快确认并在修复后公开说明。

## 范围

本仓库是观企：A 股公开财报与行情的研究复核流水线 + 静态卡片站点。重点关注：

- `pipeline/` 下的采集 / 计算 / 渲染脚本与 `pipeline/run_daily.py` 调度
- GitHub Actions 工作流（`daily-delivery.yml`）的权限与注入面
- 静态页面前端脚本（公司卡片、每日复核简报、高股息介入观察、交接记录）的注入 / XSS
- 提交进仓库的凭据、Token 或个人信息泄露
- 依赖供应链与 GitHub Actions 工作流权限问题

不包含：行情与财报数据本身的准确性争议、第三方数据源页面（请按页面免责声明以交易所公告与公司定期报告原文为准）。

## 已知设计

- 仓库不含任何密钥；CI 使用 GitHub 内置 `GITHUB_TOKEN` 且权限最小化（`contents: write` / `pages: write` / `id-token: write`）。
- 站点是纯静态文件，没有服务端、不接收用户输入、不提供交易或下单能力。
- 数据只来自公开接口与公开披露；页面为研究复核记录，**不构成任何投资建议**。
- 流水线对外部抓取做了超时与异常兜底，失败时保留上一版产物，不中断交付。
