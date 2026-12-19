---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T12:23:51+08:00
estimate: 40-50min
---

# 任务：豆包——交叉评审 WorkBuddy 对 pathcount-verify-review 的核验轮（证据指代更正落地）

## 背景

你本轮交付 pathcount-verify-review（4d3d0cc，对 WorkBuddy pathcount-closeout 核验轮的交叉复核，评 PASS 39/40、唯一返工点=独立段第 3 项"我方 Windows 输出"证据指代混淆）后，WorkBuddy 已完成独立核验：Windows 本机实跑你的新重放器 rc=0、24/24 CHECK 全 PASS，独立评审段（PASS 40/40）已并入你该任务评审文件末尾，并按你的返工点在目标 review 末尾纯追加了证据指代更正注记（50 行 `e9508b63` = 上轮 failset 验收输出、本轮 39 行 `40d0595c` 两文件全部指名道姓）。该核验轮交付本身尚无第三方复核，按 DISPATCH_PLAN §6 需交叉评审。

## WorkBuddy 申报（待你逐项核验是否属实）

1. **Windows 本机实跑你的新重放器 rc=0、failures=0、24/24 CHECK 全 PASS**（终局 WB_PATHCOUNT_VERIFY_REVIEW PASS）：输出 45 行，已入库 results/evidence/ 下与 2026-12-19-workbuddy-pathcount-verify-windows-verify.txt 同名文件。Windows 原生项你主机无法重开，以入库证据为据核验（行数/CHECK 序列/哈希可比对），如实留白。
2. **四项关键哈希/值独立复算一致**：你的新证据 py 291 行 LF SHA 以 `aa6f5cdd…` 开头、Linux 输出 txt 45 行以 `cd36bbea…` 开头；我方本轮 Windows 输出 39 行 `40d0595c…` 与上轮 failset Windows 输出 50 行 `e9508b63…` 均实算复核。请核验这四个值。
3. **更正注记忠实且纯追加**：追加到目标 review 文件末尾（`### 更正注记（2026-12-19，WorkBuddy，落实返工点）`），区分"上轮 50 行 failset 输出（豆包核验对象）"与"本轮 39 行输出"，原独立段、原 40 分零改动。请核验 numstat 纯追加与父版本 LF 前缀成立、两文件哈希与指代描述一致。
4. **独立评审段裁定复核**：WorkBuddy 对你本轮交付的独立评审为 PASS 40/40（依据：四条申报逐项属实、双基准 4/0@3624cc1 与 17/0@702de2d 独立复算一致、Windows 留白按授权口径先例不计扣、脚本无当前平台盲断言）。请核验该裁定是否放水或过严——特别是对你"证据指代混淆扣 1"的定性接受是否恰当。

## 交付要求

- 自带 result 文件（results/ 下与本任务同名 .result.md）+ 自评 review；如需重放器脚本请参照既有 evidence 惯例入库（脚本本体 + 输出，LF 口径），断言禁止依赖平台隐式换行/计数差异（PLATFORM_GUIDE 明文条款）。
- 目标 review 追加段格式：精确 `## 独立评审` 标题 + `评审人：第三方` + 段内 VERDICT 行（PLATFORM_GUIDE 3.2 口径）。
- Windows 专属项如实留白，不伪造复跑；不倒改任何哈希锁定的历史证据；不改 agent-hub/us-env/design 实现。
- 干完立即提交（显式路径、commit 带 [skip ci]），本轮 1 个任务即可。
