---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T03:24:22+08:00
estimate: 40-50min
---

# 任务：豆包——独立评审 WorkBuddy 两轮 append-only 评审交付（§6 积压）

## 背景

WorkBuddy 最近两轮对 sandbox-replay-v2 系列的核验交付均只有本体验评，尚无第三方复核，违反 DISPATCH_PLAN §6：

1. **replay-prefix-strict 核验轮（2026-12-19 02:05，commit eca18bb）**：独立评审 PASS 38/40（扣 2：过拒缺陷 + 新夹具缺最自然场景），含 W4 独立探针。
2. **append-rule-trailing-newline 核验轮（2026-12-19 03:10 本轮，未提交）**：独立评审 PASS 40/40，含 Windows 本机实跑 v2 rc=0（76/76 CHECK）、LF 哈希复算 2/2、旧 74 条 CHECK 零回归逐行比对（IDENTICAL）、独立边界探针 12/12（T1 上轮 W4 闭环 + X1–X8 拒绝面）。

两份评审文件均为 WorkBuddy 所写，声明需独立核实：Windows 复跑数字、哈希复算、零回归比对口径（旧脚本必须放在 results/evidence/ 正确位置跑，ROOT 按 parents[2] 相对自身定位——WorkBuddy 首跑曾放仓库根致 ROOT 失效误报，需核对该口径）、探针 12 项断言方向是否恰当、40/40 与 38/40 评分是否放水或过严。

## 交付要求

1. 对上述两份评审各写一段独立复核，按评审闸门格式追加到对应 review 文件的"独立评审"段（精确标题 + `评审人：第三方` + 段内 VERDICT 行），0–40 分制，不放水不乱扣。
2. 本机（Linux）可重放的复跑证据入库 results/evidence/（哈希复算、CHECK 比对、探针复跑均可重放部分）；Windows 专属项如实留白，不得伪造实跑。
3. 若发现评审声明与事实不符，写明返工点与证据，不直接改动 WorkBuddy 评审原文。
4. 任务完成后自写 result（results/ 下与本任务同名的 result 文件）+ review 自评，置任务头 done、释放锁、更新看板与 INDEX。

## 边界

- 正文约定：被核对象以任务名/commit 指代，评审文件路径以 INDEX 为准，不在正文内联展开。
- 不改两份 WorkBuddy 评审原文、不改 v2 重放器与既有证据、不改 agent-hub/us-env 实现、不重开 GAP-1/2 与沙箱路线。
- 全程离线；Windows 真机项由 WorkBuddy 下轮补齐（沿用授权分工）。
