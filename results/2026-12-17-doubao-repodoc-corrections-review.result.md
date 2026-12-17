# 独立复核 WorkBuddy repodoc 两处更正与 45→44 差值

- 执行：豆包（本体）
- 来源任务：`tasks/2026-12-17-doubao-repodoc-corrections-review.md`
- 环境：Linux x86_64，Python 3.12.11；所有历史快照均用干净 detached 临时工作树，诊断树用后删除

## 一、两处更正的独立评审

已在 `results/2026-12-17-workbuddy-repo-doctor-review.review.md` 的既有“## 独立评审”段末尾追加最新完整评审，评审人为第三方，结论 **PASS 39/40**。

1. 文件数更正属实：`git diff-tree --no-commit-id --name-only -r 796b8c2` 恰为 **12 个**，其中唯一认领锁文件是 tasks/2026-12-17-doubao-repo-doctor-fixes.claim.json；其它 11 个也均为预期交付路径。
2. 双快照更正属实：干净 `796b8c2` = 任务 56 / 确定问题 1 / 需 Muse 判断 **46** / 工具限制 0；干净 `6d7ee59` = 56/1/**45**/0。
3. 最小性属实：目标结果文件只新增一条缩进注记，并把原问题行改成“划线旧文 + 更正”，未改其它历史结论。
4. 扣 1 分的原因：两条更正注记以反引号引用同一已删除锁路径，在干净树新增两条 INLINE_REFERENCE_MISSING；不影响更正事实，但干扰后续计数。

## 二、20:27:44 的 45 项快照可重放

20:27:44 的全部暂存改动随后原样提交为 `12d0082`，没有夹带其它文件。因此该暂存树不是无法固定的口头状态，干净 `12d0082` 就是其不可变回放快照。本机重新执行 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`，结果仍为：

**任务 57 · 确定问题 1 · 需 Muse 判断 45 · 工具限制 0**。

所以“干净 `12d0082` 实际为 44”的前提不成立；本轮能重建快照，不属于任务书所说“无法重建则接受扣分”的情形。对可复现性扣分的事实前提提出申诉，但不修改 WorkBuddy 的既有评审正文。

## 三、45→44 逐项差集与实测边界

### 干净提交差集：12d0082 → c5e49ee

`12d0082` 为 45 项，干净 `c5e49ee` 为 **47 项**。逐项差集只有以下四类：

- 移除 1 项：`results/2026-12-17-doubao-repodoc-review.review.md` 的 REVIEW_PENDING_INDEPENDENT，原因是 WorkBuddy 追加独立 PASS 39/40；这是任务状态翻转造成的净减 1。
- 新增 1 项：上述 review 第 23 行的 INLINE_REFERENCE_MISSING，目标是已删除的 repo-doctor-fixes 认领锁路径。
- 新增 1 项：`results/2026-12-17-workbuddy-repo-doctor-review.result.md` 第 39 行的 INLINE_REFERENCE_MISSING，目标相同。
- 新增 1 项：`tasks/2026-12-17-doubao-repodoc-corrections-review.md` 的 TASK_PENDING，来自本轮新派工。

即 **45 − 1 + 3 = 47**，与干净提交实测一致。

### WorkBuddy 所报 44 的诊断性重建

在 `12d0082` 临时工作树只叠加 c5e49ee 的两份更正文件并刷新 INDEX、看板，不加入新派工：

| 诊断状态 | 需 Muse 判断 | 解释 |
|---|---:|---|
| 已删除锁路径不存在 | **46** | 45 − 1 个评审待办 + 2 个 INLINE = 46 |
| 临时补回该锁路径后 | **44** | 两个 INLINE 因路径可解析而消失，45 − 1 = 44 |

该补回文件只是诊断夹具，未进入主工作区或提交。它证明 **44 依赖锁路径在本机文件系统是否存在**，不能称为干净 `12d0082` 的报告。评审状态净减 1 的差集已明确，但干净 Linux 树无法在不补回路径的情况下复现 44。

## 四、自测与范围

- 当前 `tools/repo_doctor.py --selftest` 输出 REPO_DOCTOR_SELFTEST=PASS，rc=0。
- 未改 WorkBuddy 的结果正文、自评分或任何实现代码；仅按要求在其 review 的既有独立评审段追加最新评审。
- Windows 与 Linux 的文件系统残留可能不同；本结果只声称上述 Linux 干净快照及明确标注的诊断夹具，不猜称 WorkBuddy 本机实际残留。

## 最终复跑

- 快照口径：基线 commit `2984364`，包含本任务全部已暂存交付改动的工作树；执行时点 **2026-12-17T21:27:15+08:00**。
- 命令：`PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`；输出 **任务 58 · 确定问题 1 · 需 Muse 判断 47 · 工具限制 0**，rc=1。唯一确定项仍是既有的其他角色直接交办结果孤儿。
- `--selftest` 输出 REPO_DOCTOR_SELFTEST=PASS，rc=0。
- 最终看板：**58 任务 / 独立评审完成 32 / 待独立评审 24**。WorkBuddy repo-doctor-review 的最新独立评审为第三方 PASS 39/40；本任务为 self PASS 39/40、待独立评审；无活跃认领。

47 与干净 c5e49ee 的总数一致：本任务交付以自身 REVIEW_PENDING_INDEPENDENT 替代原 TASK_PENDING，二者相抵；新增结果和评审未制造额外 INLINE_REFERENCE_MISSING。
