# 估值-基本面-机构预期提醒 v2.0 → v2.1 → v2.1.1 与第三方审计基线（tag v2.1.1）

| 字段 | 内容 |
|---|---|
| 记录 ID | `20261224-radar-v20-v211` |
| 起止时间 | 2026-12-23 深夜 ～ 2026-12-24 09:55（北京时间） |
| AI 工具 / 客户端（`ai_tool`） | WorkBuddy（本机助手） |
| 模型（`model`） | 未逐笔记录 / unknown |
| 设备标签 / 环境 | 原工作机 PC-Windows |
| 证据依据 | 远端 commit `43c498a`/`f5b5758`/`28263d1`/`f95f65a`、tag `v2.1.1`、当前仓 `CHANGELOG.md`、`本期交付/第三方审计说明书-china-quality-equity-research-v2.1.1.md`、本机 memory `2026-12-23.md`（续 12-24 段） |
| 涉及仓库 | `logic77lhl/china-quality-equity-research`（Public） |
| 任务状态 | 已完成并推送打 tag（后被 v2.2 工作树替换，历史保留在 tag） |

## 1. 用户原始意图与指令要点
- 建立中国优秀企业名单与估值水位/基本面/机构一致预期的综合提醒体系，要求可审计、可复算、边界中性（不输出买卖建议与目标价）。
- 过程中经历外部/第三方复核意见，需要逐项修正标签语气与口径，并给一份可交给独立第三方审计的说明书。

## 2. 版本轨迹（commit 均为北京时间 UTC 换算前原记录见 git）
- `43c498a` `feat: China quality equity research list & valuation-fundamental-consensus alert system v2.0`：v2.0 首次进公开仓。
- `f5b5758` `fix(v2.1)`：修正前瞻 PE 与 M 层要求回报率（M 层 `r_req` 修正为 **7.5%**）、修正计数、冻结快照 `manifest`（`data/snapshots/2026-12-24/`）、加测试、LICENSE、标签语气中性化、P1a dossier。
- `28263d1` `fix(v2.1.1)`：PE 变动说明 99/99、覆盖 raw **104** vs effective **99** 口径标注（「预期覆盖不足 / 景气修复中」等中性边界标签），测试扩到 **14** 项。
- `f95f65a` `docs(audit)`：加入 526 行《第三方审计说明书》（受审 commit、5 分钟复现、8 个数据文件 sha256 清单、公式阈值、v2.1→v2.1.1 修订轨迹、105 行应得输出、12 家固定样本复算表、8 个边界样本、T1–T10 审计程序），并创建 lightweight **tag `v2.1.1` → `f95f65a`**。
  - 当时推送方式：git push 网络不稳，改用 **GitHub API** 推送提交并创建 tag。

## 3. 关键口径与快照数字（仅对 tag v2.1.1 有效）
- 估值提醒记录 **105** 条（84 主名单 + 9 观察池 + 12 漏网补录），`model_version="v2.1.1"`、`snapshot_id="2026-12-24"`。
- 无风险利率 10 年国债 **1.52%**（2026-12-23）、ERP 5.5%；核心/其他要求回报率对应后续高股息 r_req 对照的核心 6.5 / 其他 7.5 体系（注意 M 层 7.5% 与核心 6.5% 分层，具体见说明书原文）。
- 总单当时 168 条（151 条上市公司记录，4 对同主体去重后 147 家唯一企业 + 17 只 ETF）。

## 4. 改动的文件（以 tag v2.1.1 树为准，不是当前 main）
- `scripts/`（3 个估值脚本）、`tests/`（14 项测试）、`data/snapshots/2026-12-24/`（8 个数据文件 + manifest）、`docs/03-valuation-alert/`、`docs/04-audit/第三方审计说明书-v2.1.1-2026-12-24.md`、`dossiers/`、`README.md`、`CHANGELOG.md`、`LICENSE`、`NOTICE.md`。

## 5. 测试与验证
- tag 当时测试 14 项通过（详见说明书与 commit message）。

## 6. 给后来者的提醒
- 当前 `main` 的 `本期交付/第三方审计说明书-china-quality-equity-research-v2.1.1.md` 里写的 `data/snapshots/2026-12-24/`、`docs/03-valuation-alert/`、`tests/` 14 项，**在当前 main 目录树里不存在**，要复现它们必须 `git checkout v2.1.1`（或 `git show v2.1.1:<路径>`）。
