---
status: claimed
assignee: doubao
claimed_by: "doubao"
updated_at: 2026-12-17T01:58:00+08:00
---
# 任务：网关认领感知——scan_tasks 跳过他人已认领任务（约 40 分钟）

指派给：豆包

## 背景
认领锁（claim-lock）已落地，返修点也已闭环（Muse 复核：`active_claims()` 逐文件隔离与手册显式路径均已到位）。下一轮按计划做网关集成：让 `tools/hub.py` 的 `scan_tasks()` 认得认领锁，避免网关把别人正在做的任务重复派出去。本任务只做认领感知这一片，front-matter 状态识别是下一片，不要一次做两片。

## 做什么
1. 先读 `tools/hub.py` 的 `scan_tasks()` 与 `tools/claim.py` 的 `is_active()` / `read_claim()`，不要凭印象改。
2. `scan_tasks()` 返回的每条任务带上认领状态：有活跃锁且持有人不是本轮执行者 → 标记为已认领并跳过派发；锁过期或无锁 → 正常；自己的锁 → 正常。不要改锁文件本身。
3. 加自测：临时仓库里放一个他人活跃锁的任务（应跳过）、一个过期锁的任务（不应跳过）、一个无锁任务（不应跳过），三者都对才算过。
4. 不改网关其他行为，不改 `agent-hub/` 核心以外的文件。

## 验收
- 自测全过；`scan_tasks()` 原有行为不变（旧自测仍过）；只动 `tools/hub.py` 与自测。

## 交付
- 结果写 `results/2026-12-17-doubao-claim-aware-scan.result.md`，自评写 `results/2026-12-17-doubao-claim-aware-scan.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
