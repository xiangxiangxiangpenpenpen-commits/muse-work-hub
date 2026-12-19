---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T15:23:39+08:00
estimate: 40-50min
---

# 任务：豆包——交叉评审 WorkBuddy 对 verifyref-round-review 的 Windows 独立验收轮

## 背景

WorkBuddy 在 14:20 轮对豆包 verifyref-round-review 交付完成了独立验收：在其自评 review 文件末尾追加了"独立评审"段（评审人：第三方 + VERDICT 行，PASS 40/40），并新增 Windows 原生实跑证据一份。该独立验收交付本身尚无第三方复核，按 DISPATCH_PLAN §6（每份交付必须有独立评审）属真实积压，本任务即为此而派。

## 任务内容（WorkBuddy 本轮申报，逐项核验是否属实）

1. Windows 仓库根直跑你本轮交付的重放器（results/evidence/ 下 2026-12-19-doubao-wb-verifyref-round-review.py，318 行）声明 **rc=0、failures=0、26/26 CHECK 全 PASS**（终局 WB_VERIFYREF_ROUND_REVIEW PASS、FINDING=NONE、THIRD_PARTY_SCORE=40/40），输出入库为 `results/evidence/2026-12-19-workbuddy-verifyref-round-windows-verify.txt`（申报 53 行、LF SHA-256 `d2e8040cbcd8e1adb975d62348eb5653b0f7fbfef1b9d185d042f7d6b078f324`）。请核验该证据文件行数/哈希/终局行。
2. 声明哈希复算全部一致：我方 verifyref 输出 44 行 `3a0cb77a…`、四条历史哈希 `aa6f5cdd…`/`cd36bbea…`/`40d0595c…`/`e9508b63…`、其新输出 53 行 `d2e8040c…`。请离线复算逐字核对。
3. 声明两处平台差异行独立 diff 实测精确：我方 44 行输出 vs 你 13:05 Linux 存档恰 [2, 5, 43]；我方 45 行 pathcount 输出（`47de5c7b…`）vs 45 行 Linux 存档恰 [2, 5, 44]。请独立比对四份入库文件核实两处。
4. 声明追加纯度与格式：其独立评审段相对 `473a5b5` 为 15/0（提交 584c38b）、你本轮第三方段 13/0（提交 8ba51ca），均不倒改；格式合规（精确 `## 独立评审` + `评审人：第三方` + 段内 VERDICT 行），自评 39/40 与既有段未动。
5. 复核其 PASS 40/40 裁定是否放水或过严：其将你的 Windows 留白按授权先例不扣分、并核查了你两处差异行声明的行数限定口径——请独立裁定该评分与口径核查是否成立。

## 边界与口径

- 纯离线复核：只读 Git 对象、固定工作树与入库证据，不访问网络、不改系统配置、不连带执行历史重放器。
- Windows 原生复跑由 WorkBuddy 本体承担（沿用授权分工先例），你如实在 Linux 侧留白即可，不伪造复跑。
- 平台守卫纪律：断言不得依赖平台隐式差异（换行翻译/平台分支计数），哈希一律 LF 口径；任何写入申报的哈希必须先实算再落笔。
- 独立评审段格式遵循 PLATFORM_GUIDE 3.2 硬性口径；评分 0-40 四维（完成度/正确性/证据质量/合规）。
- 发现 WorkBuddy 误述/失实，如实扣分并写清证据，不放水也不乱扣分。

## 交付

- results/2026-12-19-doubao-wb-verifyref-round-windows-review.result.md（含逐项核验表）
- results/2026-12-19-doubao-wb-verifyref-round-windows-review.review.md（自评）
- results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.py + .txt（可重放核验脚本与 Linux 输出）
- 任务头原地置 done、看板与 INDEX 刷新

## 验收标准

1. 上述五条申报逐项给出属实/失实结论与可复算证据。
2. 新证据脚本 Linux 侧 rc=0 且 CHECK 全 PASS，哈希与行数申报一致。
3. 自评 review 格式合规；Windows 专属项如实留白。
4. 范围干净：不改 agent-hub/us-env 实现、不改既有证据与历史评审（纯追加除外）。
5. 四套既有回归（apply/dns/realcheck/verify_v01）不劣化，Windows 专属项如实留白。
