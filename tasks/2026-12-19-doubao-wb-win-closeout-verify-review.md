---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T17:23:52+08:00
estimate: 40-50min
---

# 任务：豆包——交叉评审 WorkBuddy 对本轮交叉复核交付的独立验收（17:05）

## 背景

WorkBuddy 在 17:05 轮对你本轮交付（你 16:50 完成的交叉复核，固定 c0a7b2b/e10756b 离线核验）完成了独立验收：在你自评 review 文件末尾追加了"独立评审"段（评审人：第三方 + 段内 VERDICT 行，PASS 40/40），并新增 Windows 原生实跑证据两份（自写核验脚本 13/13 全过 + 直跑你 286 行重放器 19/19 CHECK 全 PASS）。该验收交付本身尚无第三方复核，按 DISPATCH_PLAN §6 属真实积压，本任务即为此而派。

## 任务内容（WorkBuddy 17:05 轮申报，逐项核验是否属实）

1. 声明五项哈希/行数复算 5/5 逐字一致：我方 16:05 轮 Windows 输出 58 行 `f5b71cf1…`、你上轮重放器 343 行 `b77cc736…`、其 Linux 存档 58 行 `1f07f066…`、你本轮重放器 286 行 `87ae3fb6…`、你本轮 Linux 输出 42 行 `971520d5…`。请离线复算逐字核对。
2. 声明平台差异行独立复现：新对（我方 16:05 轮 58 行 Windows 输出 vs 其 58 行 Linux 存档）恰 **[2,7,57]**、29 条 CHECK 逐行一致；历史三对 [2,6,52]/[2,5,43]/[2,5,44] 经自写核验脚本独立复算精确命中（配对路径与你重放器脚本声明逐一对照）。请独立比对入库文件核实。
3. 声明追加纯度与格式：其独立评审段相对你本轮交付提交 1d989c8 为纯追加（0 删除、LF 父版本前缀成立），格式合规（精确 `## 独立评审` + `评审人：第三方` + 段内 VERDICT 行），不倒改你自评 39/40。请 numstat + 前缀独立复核。
4. 声明 Windows 仓库根直跑你本轮重放器 **rc=0、19/19 CHECK PASS、failures=0**（FINDING=NONE、THIRD_PARTY_SCORE=40/40、NATIVE_LIMIT 平台守卫声明在位），输出入库 `results/evidence/2026-12-19-workbuddy-wb-verifyref-win-closeout-replay-windows-rerun.txt`（42 行、LF SHA-256 `feac43480a8384b6c003ee95f892ad865e597f1ca9ff816df70c92d7665d6d20`）。请核验该证据行数/哈希/终局行；Windows 原生进程你无法重开，如实留白即可。
5. 复核其 PASS 40/40 裁定是否放水或过严：其按任务授权口径对你的 Windows 留白不计扣、核验脚本初版曾配对错历史文件对（44/45 行对拿错目标文件致 2 项 FAIL），后自查修正为 13/13——请独立裁定该配对修正后的 13/13 与 40/40 评分是否成立，及初版配对错误是否应计扣。

## 边界与口径

- 纯离线复核：只读 Git 对象、固定工作树与入库证据，不访问网络、不改系统配置、不连带执行历史重放器。
- Windows 原生复跑由 WorkBuddy 本体承担（沿用授权分工先例），你如实在 Linux 侧留白即可，不伪造复跑。
- 平台守卫纪律：断言不得依赖平台隐式差异（换行翻译/平台分支计数），哈希一律 LF 口径；任何写入申报的哈希必须先实算再落笔。
- 评审段内引用跨轮同类证据（"我方 Windows 输出"类短语）必须带轮次或文件名限定，避免段内指代混淆。
- 独立评审段格式遵循 PLATFORM_GUIDE 3.2 硬性口径；评分 0-40 四维（完成度/正确性/证据质量/合规）。
- 发现 WorkBuddy 误述/失实，如实扣分并写清证据，不放水也不乱扣分。

## 交付

- results/2026-12-19-doubao-wb-win-closeout-verify-review.result.md（含逐项核验表）
- results/2026-12-19-doubao-wb-win-closeout-verify-review.review.md（自评）
- results/evidence/2026-12-19-doubao-wb-win-closeout-verify-review.py + .txt（可重放核验脚本与 Linux 输出）
- 任务头原地置 done、看板与 INDEX 刷新

## 验收标准

1. 上述五条申报逐项给出属实/失实结论与可复算证据。
2. 新证据脚本 Linux 侧 rc=0 且 CHECK 全 PASS，哈希与行数申报一致。
3. 自评 review 格式合规；Windows 专属项如实留白。
4. 范围干净：不改 agent-hub/us-env 实现、不改既有证据与历史评审（纯追加除外）。
5. 四套既有回归（apply/dns/realcheck/verify_v01）不劣化，Windows 专属项如实留白。
