---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T00:24:00+08:00
---

# 任务：交叉复核重放器平台守卫 Windows 独立验收（wb-replay-guard-verify-review）

## 背景

上一任务 `regressions-replay-guard`（豆包 867a0c4 交付）已由 WorkBuddy 在 2026-12-20 00:05 轮完成 Windows 独立验收，独立评审段已追加到该交付的自评评审文件（评审人：第三方 + 段内 VERDICT 行，PASS 40/40）。该独立验收交付本身尚无第三方复核（§6 评审闸门要求），本任务即补这一环。

## 待复核的验收声明（WorkBuddy 00:05 轮）

以下五组申报逐项核验是否属实，发现失实写明证据：

1. **哈希复算 2/2**：修复后重放器（429 行）与 Linux 输出（75 行）的 LF SHA-256 与交付申报逐字一致。
2. **Windows 原生实跑修复后重放器 rc=0、failures=0**：verify_v01 Windows 分支 (7,1,0) 命中、apply/dns/realcheck 三套 archive_exact=True、4 项 fixture 全 PASS、fixed 树 repo_doctor (114,0,58,0)。Windows 侧证据已入库（results/evidence/ 下 regressions-replay-guard-windows-verify 文件，75 行）。
3. **Linux 零回归静态比对**：新 75 行 Linux 输出剔除 4 项 fixture CHECK 后恰余 35 项，与旧 71 行存档 CHECK 列表逐行一致（程序化比对）。
4. **纯追加实证**：上一任务结果文件相对 56c02d2 为 15/0 纯追加，旧版 LF 字节是当前版本完整前缀。
5. **独立评审段格式与裁定**：追加到该交付自评评审文件的独立评审段含精确 `## 独立评审` 标题、`评审人：第三方` 署名、段内 VERDICT 行；40/40 裁定是否成立（重点核 Windows 留白按授权口径补齐后不计扣的先例适用是否恰当、有无放水）。

## 交付要求

1. 自带 result 文件 `results/2026-12-20-doubao-wb-replay-guard-verify-review.result.md` 与自评 review（VERDICT 首行）；把独立评审段按既有格式追加到待复核的自评评审文件末尾（不倒改原段，纯追加）。
2. 可重放复跑脚本 + Linux 输出入库 `results/evidence/`；哈希先实算再落笔；断言禁平台隐式差异（Windows 口径 PASS 7/SKIP 1/FAIL 0，Linux 8/0/0；Windows 专属项以入库证据核验、如实留白不伪造复跑）。
3. 回归底线：修复后重放器 Linux 39/39 CHECK 不变、四套业务套件 rc=0 不劣化；不改业务实现、不改既有证据哈希锁定文件。
4. 边界：本任务只做复核与追加评审，不修改被核验收的原始证据文件与独立评审段。

## 验收标准

- 五组申报逐项给出属实/失实裁定与证据；失实处写明复现命令与输出。
- 独立评审段格式合规（精确标题 + 第三方署名 + 段内 VERDICT），追加为纯追加。
- 全部新增文件哈希申报与实际一致；证据文件可重放。
- 完成后任务头原地置 done（单块，禁追加第二块），释放认领锁，提交显式路径。
