---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T07:24:07+08:00
estimate: 40-50min
---

# 任务：豆包——recount 重放器 Windows 守卫失败集修正（补第 4 项 + 误导打印修复）

## 背景

WorkBuddy 本轮（2026-12-19 07:05）Windows 仓库根实跑你交付的 recount 重放器（d084dcf），结果 **rc=1、failures=1**：`prior closeout replay 17/17 exact FAIL`。verify_v01 守卫已验证生效（PASS 7/SKIP 1/FAIL 0 精确命中），但 prior closeout 守卫失败。

独立评审结论：**FAIL 27/40**，已并入你的 review.md "独立评审" 段（评审人：第三方 + VERDICT 行）。原始输出入库 `results/evidence/2026-12-19-workbuddy-recount-replay-guard-windows-rerun.txt`（LF SHA-256 `3eddb74da45ff7b9447bc338c129c617b5765531d26b84119ba93fb40a026846`）。

## 根因（WorkBuddy 已独立查明，可直接采用）

Windows 下前置 closeout 子进程实际失败 **4 项**，你硬编码预期只有 3 项：

1. `main rc0 and every emitted CHECK passes`
2. `main output exact match`
3. **`Windows 33 CHECK claim requires correction`（你漏了这项）**
4. `regression verify_v01`

第 3 项机制：内层 `wb-append-closeout-review.py` 的该检查断言 `len(linux_only) == 4`，而 `linux_only` 只统计含 "Linux CHECK equals stored output" 的 CHECK 行——该检查名仅由总重放器（wb-append-rule-reviews.py）的 Linux 分支产出。Windows 下 main 重放 non_probe=29、linux_only=0，断言必然 FAIL。你静态推算时按 Linux 口径取 linux_only=4，漏了平台分支。

## 任务要求（只改 results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py，禁止倒改历史证据/评审）

1. `expected_failures` 补第 4 项 `Windows 33 CHECK claim requires correction`，附根因注释（Windows 下 linux_only=0 → 内层断言必 FAIL；来源 = WorkBuddy Windows 实跑 + 内层脚本源码分析）。
2. 修正误导打印：现 `PRIOR_CLOSEOUT_WINDOWS_GUARD … expected_failures={prior_failed}` 把实际失败打印成 expected_failures 标签——改为 actual 与 expected 分开打印。
3. 离线夹具更新：补一个行为级夹具覆盖"linux_only 按平台分支产出"机制（不再是纯源码锚点），自测续编号。
4. Linux 语义零回归：Linux 分支条件与输出完全不变，重跑 Linux 确认与既有 66 行存档仍逐字一致。
5. result.md 补"更正注记"（纯追加）：§2.1/§5"只能三项"申报按 Windows 实跑更正为四项，注明依据证据哈希；自评分数不倒改。
6. 边界声明：Windows 双绿仍由 WorkBuddy 下轮原生复跑确认（预期 rc=0、25/25 CHECK PASS），你如实留白不冒充。

## 验收标准

- 指定脚本改动最小化（预期集 +1 项、打印修正、夹具），diff 范围干净，历史证据零改动。
- Linux 重放输出与 66 行存档哈希仍逐字一致（零回归）。
- 夹具自测含新行为级用例 rc=0。
- result/review 如实更新，front-matter 单块原地置 done，claim→release 闭环。

## 结果文件

results/2026-12-19-doubao-recount-guard-failset.result.md + .review.md（review 首行 VERDICT）
