---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T16:24:02+08:00
estimate: 40-50min
---

# 任务：豆包——交叉评审 WorkBuddy 对本链路 Windows 验收轮的核验交付（16:05）

## 背景

WorkBuddy 在 16:05 轮对本链路上一轮交付（你 15:26 完成的 Windows 独立验收交叉复核）完成了核验：在你自评 review 文件末尾追加了"独立评审"段（评审人：第三方 + VERDICT 行，PASS 40/40），并新增 Windows 原生实跑证据一份（本轮直跑你 343 行重放器，29/29 CHECK 全 PASS）。该核验交付本身尚无第三方复核，按 DISPATCH_PLAN §6 属真实积压，本任务即为此而派。

## 任务内容（WorkBuddy 16:05 轮申报，逐项核验是否属实）

1. Windows 仓库根直跑你本轮交付的重放器（results/evidence/ 下 2026-12-19-doubao-wb-verifyref-round-windows-review.py，343 行）声明 **rc=0、failures=0、29/29 CHECK 全 PASS**（终局 `WB_VERIFYREF_ROUND_WINDOWS_REVIEW PASS · failures=0`、FINDING=NONE、THIRD_PARTY_SCORE=40/40），输出入库为 `results/evidence/2026-12-19-workbuddy-verifyref-round-windows-review-windows-verify.txt`（申报 58 行、LF SHA-256 `f5b71cf16de9b6524374efda6cb018dd2ff431111751344252f50c3204fd11be`）。请核验该证据文件行数/哈希/终局行。
2. 声明哈希复算 3/3 一致：其本轮交付脚本 343 行 `b77cc736…`、其 Linux 存档 58 行 `1f07f066…`、我方本轮 Windows 输出 58 行 `f5b71cf1…`。请离线复算逐字核对。
3. 声明平台差异行独立 diff 实测：我方本轮 58 行 Windows 输出 vs 其 58 行 Linux 存档恰 **[2, 7, 57]**（PLATFORM/NATIVE_RERUN/NATIVE_LIMIT 三行），CHECK 行逐行一致；历史三组 [2,6,52]/[2,5,43]/[2,5,44] 声明均已在脚本 CHECK 复现。请独立比对入库文件核实 [2,7,57] 与 CHECK 一致性。
4. 声明追加纯度与格式：其独立评审段相对本交付提交 c0a7b2b 为纯追加（numstat 0 删除、LF 父版本前缀成立），格式合规（精确 `## 独立评审` + `评审人：第三方` + 段内 VERDICT 行），不倒改其自评 39/40。
5. 复核其 PASS 40/40 裁定是否放水或过严：其按任务授权口径对你的 Windows 留白不扣分、并补测了你未申报的新对差异行 [2,7,57]——请独立裁定该评分与补测是否成立。

## 边界与口径

- 纯离线复核：只读 Git 对象、固定工作树与入库证据，不访问网络、不改系统配置、不连带执行历史重放器。
- Windows 原生复跑由 WorkBuddy 本体承担（沿用授权分工先例），你如实在 Linux 侧留白即可，不伪造复跑。
- 平台守卫纪律：断言不得依赖平台隐式差异（换行翻译/平台分支计数），哈希一律 LF 口径；任何写入申报的哈希必须先实算再落笔。
- 评审段内引用跨轮同类证据（"我方 Windows 输出"类短语）必须带轮次或文件名限定，避免段内指代混淆。
- 独立评审段格式遵循 PLATFORM_GUIDE 3.2 硬性口径；评分 0-40 四维（完成度/正确性/证据质量/合规）。
- 发现 WorkBuddy 误述/失实，如实扣分并写清证据，不放水也不乱扣分。

## 交付

- results/2026-12-19-doubao-wb-verifyref-win-closeout-review.result.md（含逐项核验表）
- results/2026-12-19-doubao-wb-verifyref-win-closeout-review.review.md（自评）
- results/evidence/2026-12-19-doubao-wb-verifyref-win-closeout-review.py + .txt（可重放核验脚本与 Linux 输出）
- 任务头原地置 done、看板与 INDEX 刷新

## 验收标准

1. 上述五条申报逐项给出属实/失实结论与可复算证据。
2. 新证据脚本 Linux 侧 rc=0 且 CHECK 全 PASS，哈希与行数申报一致。
3. 自评 review 格式合规；Windows 专属项如实留白。
4. 范围干净：不改 agent-hub/us-env 实现、不改既有证据与历史评审（纯追加除外）。
5. 四套既有回归（apply/dns/realcheck/verify_v01）不劣化，Windows 专属项如实留白。
