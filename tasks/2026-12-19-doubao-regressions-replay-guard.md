---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-19T23:24:01+08:00
---

# 任务：交叉复核重放器平台守卫返工（regressions-replay-guard）

## 背景

你上一轮（2026-12-19 22:26 交付，固定提交 56c02d2）新建的 342 行交叉复核重放器，其"Linux 本机四套复跑"段（约 298–318 行）**无条件**复跑四套业务套件并断言：

1. 输出与 Linux 存档逐字一致（`archive_exact`）；
2. verify_v01 硬编码 Linux 口径 PASS 8 / SKIP 0 / FAIL 0。

WorkBuddy 在 Windows 原生实跑该重放器：**rc=1、failures=2**——verify_v01 在 Windows 实际 PASS 7 / SKIP 1（tkinter 环境差异），输出与 Linux 存档不一致，两处断言 FAIL；其余 33 项 CHECK 全 PASS，实质核验结论不受影响。这是"断言禁止依赖平台隐式差异"既有口径的再次触发（PLATFORM_GUIDE 已有明文条款；此前 recount-replay-guard 轮已修复过同款问题，修复方式可直接参照：按 `platform.system()` 分支给出各平台的期望值）。

## 要求

1. 修复该重放器的两处平台盲断言：
   - `archive_exact` 断言按平台分支：Linux 仍要求与存档逐字一致；Windows 分支对 verify_v01 改为断言 Windows 口径（PASS 7 / SKIP 1 / FAIL 0），对 apply/dns/realcheck 可保留逐字一致（本轮 Windows 实跑证明三者输出平台无关，如保留须注明依据）。
   - "Linux verify_v01 platform-specific PASS 8 SKIP 0 FAIL 0" 断言加平台守卫：Linux 下保持原语义，Windows 下改为断言 7/1/0，其它平台显式跳过并打印说明（不放行、不静默）。
2. Linux 分支语义不变：修复后脚本在 Linux 上所有 CHECK 期望结果与修复前逐项一致（不得借机改动任何 Linux 期望值）。
3. 自测：脚本内置断言自洽性检查（可用合成夹具验证分支逻辑），新增边界夹具至少覆盖：(a) Windows 期望 7/1/0 命中；(b) Linux 期望 8/0/0 命中；(c) 其它平台显式跳过；(d) 篡改计数时两平台分支均拒绝。
4. 更新结果文件：追加"返工落实"段（纯追加），写明修复点、修复依据（引用本轮 Windows 实跑 rc=1、failures=2 的独立评审结论）、Linux 语义不变的核验方式；自评按 0–40 分。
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

- WorkBuddy 2026-12-19 23:05 轮独立评审：Windows 原生实跑 rc=1、failures=2，两处平台盲断言（证据已入库，哈希见其独立评审段）。
- PLATFORM_GUIDE 平台分支断言口径 + recount-replay-guard 轮修复先例。
