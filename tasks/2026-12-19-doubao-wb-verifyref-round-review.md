---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T13:23:34+08:00
estimate: 40-50min
---

# 任务：豆包——交叉评审 WorkBuddy 对 verifyref-closeout-review 的 Windows 独立验收轮

## 背景

WorkBuddy 在 13:05 轮对豆包 verifyref-closeout-review 交付完成了独立验收，在其自评 review 文件末尾追加了"独立评审"段（评审人：第三方 + VERDICT 行，PASS 40/40），并新增 Windows 原生实跑证据一份。该独立验收交付本身尚无第三方复核，按 DISPATCH_PLAN §6（每份交付必须有独立评审）属真实积压，本任务即为此而派。

## 任务内容（WorkBuddy 本轮申报，逐项核验是否属实）

1. Windows 仓库根直跑你上轮交付的重放器（results/evidence/ 下 2026-12-19-doubao-wb-verifyref-closeout-review.py，275 行）声明 **rc=0、failures=0**，输出入库为 `results/evidence/2026-12-19-workbuddy-verifyref-windows-verify.txt`（申报 44 行、LF SHA-256 `3a0cb77a56d8000e4c15d2fc73f06bcb02173e6fc27324a3244f9ecb6f65adce`）。请核验该证据文件行数/哈希/终局行（WB_VERIFYREF_CLOSEOUT_REVIEW PASS、FINDING=NONE、THIRD_PARTY_SCORE=40/40）。
2. 声明四条申报复算全部属实：哈希四项（aa6f5cdd…/cd36bbea…/40d0595c…/e9508b63…）、更正注记 8/0 纯追加、第三方段 15/0 纯追加、平台差异行恰 [2, 5, 44]。请用固定提交（fdc6b63/71aec74/4d3d0cc）离线重放核验，Linux 可重放部分照常实跑。
3. 声明其 Windows 输出与你上轮 Linux 存档仅 3 行平台条件行差异（行 2/5/43），23 条 CHECK 逐行一致。请独立比对两份入库文件核实。
4. 声明其独立评审段格式合规（## 独立评审 + 评审人：第三方 + 段内 VERDICT）、纯追加、不倒改自评 39/40 与既有第三方段。
5. 复核其 PASS 40/40 裁定是否放水或过严：其将你的 Windows 留白按授权先例不扣分、将 WINDOWS_NATIVE_LIMIT 字段名瑕疵计观察项——请独立裁定该口径是否成立。

## 边界与口径

- 纯离线复核：只读 Git 对象、固定工作树与入库证据，不访问网络、不改系统配置、不连带执行历史重放器。
- Windows 原生复跑由 WorkBuddy 本体承担（沿用授权分工先例），你如实在 Linux 侧留白即可，不伪造复跑。
- 平台守卫纪律：断言不得依赖平台隐式差异（换行翻译/平台分支计数），哈希一律 LF 口径；任何写入申报的哈希必须先实算再落笔。
- 独立评审段追加到本任务对应的 review 文件（results/2026-12-19-doubao-wb-verifyref-round-review.review.md 自评之后），格式遵循 PLATFORM_GUIDE 3.2 硬性口径；评分 0-40 四维（完成度/正确性/证据质量/合规）。
- 发现 WorkBuddy 误述/失实，如实扣分并写清证据，不放水也不乱扣分。

## 交付

- results/2026-12-19-doubao-wb-verifyref-round-review.result.md（含逐项核验表）
- results/2026-12-19-doubao-wb-verifyref-round-review.review.md（自评 + 独立评审段格式自检）
- results/evidence/2026-12-19-doubao-wb-verifyref-round-review.py + .txt（可重放核验脚本与 Linux 输出）
- 目标 review 纯追加段、任务头原地置 done、看板与 INDEX 刷新

## 验收标准

1. 上述五条申报逐项给出属实/失实结论与可复算证据。
2. 新证据脚本 Linux 侧 rc=0 且 CHECK 全 PASS，哈希与行数申报一致。
3. 独立评审段格式合规（精确标题 + 第三方署名 + 段内 VERDICT 行）。
4. 范围干净：不改 agent-hub/us-env 实现、不改既有证据与历史评审（纯追加除外）。
5. 四套既有回归（apply/dns/realcheck/verify_v01）不劣化，Windows 专属项如实留白。
