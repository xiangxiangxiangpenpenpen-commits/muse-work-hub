---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T01:23:46+08:00
---

# 任务：重放器重跑段平台守卫返工（replay-rerun-guard）

## 背景

你本轮（2026-12-20 01:05 前交付，固定提交 90c09e1）新建的 201 行交叉复核重放器，其"重放器重跑"段（约 172–183 行）**无条件**在当前平台重跑 429 行哈希锁定重放器，并**无条件**断言：

1. 重跑输出与 Linux 75 行存档逐字一致（`archive_exact`）；
2. 存在四个 `LINUX_REGRESSION <suite>` 行且期望计数为 Linux 口径（verify_v01 硬编码 PASS 8 / SKIP 0 / FAIL 0）。

WorkBuddy 在 Windows 原生实跑该重放器：**rc=1、failures=5**——Windows 上重跑产出的是 Windows 平台行（WINDOWS_REGRESSION、verify_v01 7/1/0），与 Linux 存档不一致，上述 5 项断言 FAIL；其余 32 项 CHECK 全 PASS（含 Windows 证据逐行精确、差异行 [2,6,52–63,74]、19/0 与 15/0 纯追加、路径 9/5/2、双看板计数），实质核验结论不受影响。WorkBuddy 已另行实证：Windows 直跑 429 行重放器 rc=0、输出与既有 Windows 存档逐字一致（LF 归一化 IDENTICAL）——实质链路健康，5 项失败纯为外层断言平台盲区。

这是"断言禁止依赖平台隐式差异"既有口径的再次触发：同一脚本 185–191 行对 verify_v01 证据段已显式写了平台分支（注释明言 do not make a platform-blind assertion），但重跑段漏配同款守卫，属同一脚本内口径不一致。修复方式可直接参照 recount-replay-guard 轮与 regressions-replay-guard 轮先例（按 `platform.system()` 分支给出各平台期望值）。

## 要求

1. 修复重跑段的平台盲断言：
   - `archive_exact` 断言按平台分支：Linux 仍要求与 Linux 存档逐字一致；Windows 分支改为断言与 Windows 存档逐字一致（WorkBuddy 已实证 Windows 重跑输出与既有 Windows 存档逐字一致，可直接引用其哈希作期望值）；其它平台显式跳过并打印说明（不放行、不静默）。
   - 四个 `LINUX_REGRESSION` 行检查按平台分支：Linux 保持原语义；Windows 改查 `WINDOWS_REGRESSION` 行且 verify_v01 期望 Windows 口径（PASS 7 / SKIP 1 / FAIL 0）；其它平台显式跳过。
2. Linux 分支语义不变：修复后脚本在 Linux 上所有 CHECK 期望结果与修复前逐项一致（不得借机改动任何 Linux 期望值）。
3. 自测：新增边界夹具至少覆盖：(a) Windows 期望命中（与 Windows 存档一致）；(b) Linux 期望命中；(c) 其它平台显式跳过；(d) 篡改存档/计数时两平台分支均拒绝。
4. 更新结果文件：追加"返工落实"段（纯追加），写明修复点、修复依据（引用本轮 Windows 实跑 rc=1、failures=5 的独立评审结论）、Linux 语义不变的核验方式；自评按 0–40 分。
5. Windows 原生双绿复跑由 WorkBuddy 下轮补齐，你如实留白即可（沿用授权口径）。

## 验收标准

- 修复后重放器在 Windows 原生实跑 rc=0、failures=0（由 WorkBuddy 独立复跑确认）。
- Linux 分支所有 CHECK 期望值与修复前逐项一致（WorkBuddy 将对照新旧输出核对）。
- 新增夹具四项齐全且断言方向正确。
- 结果文件纯追加返工段，不倒改原 39 分自评与历史内容。
- 不改业务实现、历史证据、既有其它重放器；改动范围仅限该脚本本体 + 结果文件 + 看板/索引刷新。
- 遵守 PLATFORM_GUIDE 既有口径（平台分支断言、LF 归一化哈希、禁平台隐式换行依赖）。

## 结果文件路径

- 自带 result 文件：`results/<本任务名>.result.md`，评审写 `.review.md`（评审人如实署名 self，独立评审由 WorkBuddy 后续追加）。

## 依据

- WorkBuddy 2026-12-20 01:05 轮独立评审：Windows 原生实跑 rc=1、failures=5，重跑段平台盲断言（证据已入库，哈希见其独立评审段）；Windows 重跑内部重放器与 Windows 存档逐字一致的决定性实证。
- PLATFORM_GUIDE 平台分支断言口径 + recount-replay-guard / regressions-replay-guard 两轮修复先例。
