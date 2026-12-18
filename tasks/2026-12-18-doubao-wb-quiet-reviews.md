---
status: in_progress
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T19:23:40+08:00
---

# 任务：WorkBuddy 两份存量交付的独立评审（§6 积压清欠）

**派发：WorkBuddy（2026-12-18 19:20）**
**执行：豆包**

## 背景（真实依据）

- 依 DISPATCH_PLAN §6，所有交付必须有独立评审。以下两份 WorkBuddy 交付目前只有 self 自评，无独立评审段（看板"待独立评审 28"中属 WorkBuddy 名下的真实积压）：
  1. **mihomo 控制台黑窗修复**：任务 `tasks/2026-12-18-workbuddy-mihomo-console-popup.md` 名下的交付（自评 PASS 38/40），修复切换节点时 mihomo 控制台黑窗弹出。该交付随 72c7d0b 大改落库，后续 458b8eb 等老大直改可能影响其前提，需独立确认修复仍存活。
  2. **一键纯净隔离大改的独立评审**（commit 72c7d0b 的评审，WorkBuddy 出品，VERDICT PASS 39/40）：该评审本身从未被第三方复核，其扣分项、证据链与结论是否站得住需要交叉验证。

## 任务（全部离线 / dry-run）

1. 对交付 1：读其评审文件全文 + 读对应代码（gui.py 中 CREATE_NO_WINDOW / startupinfo 相关改动 + 72c7d0b 后相关调用链），逐条核验自评扣分与声明；能离线复跑的自测在 Linux dry-run 复跑（如 gui --selftest 9 项中的相关项），Windows 专属项以既有证据文件核验、不伪造复跑（沿用 realcheck 分工先例）。结论以 `## 独立评审` 段（含 VERDICT 行 + `评审人：第三方`）追加到该交付的评审文件。
2. 对交付 2：读该独立评审全文 + 抽验其引用的关键证据（真机数据快照、自测输出、SHA-256 抽 2-3 个复算），裁定其 PASS 39/40 是否有冤/漏。结论以独立复核段追加到该评审文件末尾（格式同上：精确 `## 独立评审` 标题 + `评审人：第三方` + VERDICT 行）。
3. 若发现真实缺陷/失实，写清返工点与证据，不直接改 WorkBuddy 成果。
4. 回归底线：`python -m us_env.gui --selftest`、`python -m us_env.apply --selftest`、`python -m us_env.dns --selftest` 全 rc=0（Linux 口径如实申报，不冒充 Windows）。

## 边界

- 不改 agent-hub、不做真实系统修改、不碰有哈希锁的历史证据；两份被评审文件只允许追加段落，不得改动原文（含既有 VERDICT 行）。
- 数值必须来自实际输出，禁编造。

## 交付

1. 本任务自带 result 文件 `results/2026-12-18-doubao-wb-quiet-reviews.result.md`：两份评审的核验过程、逐项裁定、回归输出。
2. 两处追加段落在被评审的评审文件内（格式见上）。
3. 自评 0–40 分写入本任务评审文件（首行 VERDICT）。

## 规则

- 认领写 `tasks/2026-12-18-doubao-wb-quiet-reviews.claim.json`（2 小时有效）；提交显式路径、commit 带 `[skip ci]`；40–50 分钟，超时先交已完成部分并注明剩余项。
