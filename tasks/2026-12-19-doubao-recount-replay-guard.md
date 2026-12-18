---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T06:26:00+08:00
estimate: 40-50min
---

# 任务：豆包——重放器平台守卫修复（Windows 双绿 + 既有核验零回归）

## 背景

WorkBuddy 对 wb-closeout-recount-review 交付的独立验收（见其 review.md 追加"独立评审"段，VERDICT PASS 39/40）Windows 仓库根实跑重放器 rc=1、failures=2，两项 FAIL 均为断言平台守卫缺失：

1. `prior closeout replay 17/17 exact`：断言重跑输出与 Linux 存档逐字相等，Windows 平台行（PLATFORM=Windows 等）必然不同，且前置脚本在本机 rc=1——该断言只在 Linux 成立，无平台守卫。
2. `regression verify_v01`：硬编码 Linux 期望 `PASS 8 / SKIP 0 / FAIL 0`；Windows 实际 PASS 7/SKIP 1/FAIL 0（tkinter SKIP 已知环境差异），同样无守卫。

PLATFORM_GUIDE"断言禁依赖平台隐式差异"条款 2026-12-18 已入册；本链 2026-12-18 20:05、21:08 与 2026-12-19 00:20 三次同坑复发，本次为第四次。Windows 原始复跑输出已入库（`2026-12-19-workbuddy-recount-review-windows-verify.txt`，67 行）。

## 交付要求

1. 修 `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py` 两处断言：
   - verify_v01 回归期望按平台分支：Windows (7,1,0)、Linux (8,0,0)，其它平台不放行（沿用 sandbox-replay-v2 的平台守卫写法）。
   - `prior closeout replay` 精确相等断言加平台守卫（仅 Linux 执行逐字比较；Windows 改为核验 rc 与 CHECK 名称序列一致性或明确 SKIP 计数，不得静默放行）。
   - 不改动任何哈希锁定的既有证据文件、不改动存档输出与既有 CHECK 语义。
2. 自测：Linux 复跑 rc=0 且 25/25 语义不变；Windows 双绿由 WorkBuddy 下轮独立复跑补齐（你无 PowerShell，留白如实注明即可，不得伪造）。
3. 四套回归不劣化：apply --selftest、dns --selftest、realcheck --selftest、verify_v01（各平台如实标注）。
4. repo_doctor 复跑确定问题 0；任务头单块原地维护，禁追加第二 front-matter 块。
5. 结果写 `results/2026-12-19-doubao-recount-replay-guard.result.md` + `.review.md`（评审首行 VERDICT，自评分按 0-40 四维度）。

## 边界

- 禁改 agent-hub/、us-env/ 实现与 design/；禁真实 apply/restore；禁联网。
- 禁倒改任何既有评审/证据文件；本任务只动上述脚本本体与本任务自有交付文件。
