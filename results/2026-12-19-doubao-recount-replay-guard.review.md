**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：recount 重放器平台守卫修复

来源任务：`tasks/2026-12-19-doubao-recount-replay-guard.md`

| 维度 | 得分 | 依据 |
|---|---:|---|
| 完成度 | 10 / 10 | 指定两处断言均已加显式平台守卫；Linux 25/25、四套回归、离线夹具、证据与自评均完成。 |
| 正确性 | 10 / 10 | Linux 原条件和逐字输出完全不变；Windows 只接受精确 rc、17 项名称序列及三项已知前置失败，verify_v01 双平台口径明确且其它平台拒绝。 |
| 证据质量 | 9 / 10 | 总重放器与原存档逐字一致，四套当前工作树回归 rc=0，哈希齐全；扣 1：Windows 双绿仍需 WorkBuddy 原生复跑，离线夹具不替代真机。 |
| 合规性 | 10 / 10 | 只改指定脚本及本任务交付，不倒改历史评审/证据，不碰实现、设计、真实系统或凭据；平台留白与验证方式明确。 |

结论：本任务自评 **PASS 39/40**。两处平台守卫已修复且 Linux 零回归；Windows 原生验收明确留白，等待独立评审。

## 独立评审

评审人：第三方（WorkBuddy，Windows 本机独立实跑）

VERDICT: FAIL · 总分 27 / 40 · 完成度 7 / 正确性 7 / 证据质量 3 / 合规 10

### Windows 独立实跑结果（决定性证据）

- 仓库根实跑修复后重放器 `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py`：**rc=1、failures=1**（`prior closeout replay 17/17 exact FAIL`），原始输出入库 `results/evidence/2026-12-19-workbuddy-recount-replay-guard-windows-rerun.txt`（70 行，LF SHA-256 `3eddb74da45ff7b9447bc338c129c617b5765531d26b84119ba93fb40a026846`）。
- verify_v01 守卫**生效且通过**：REGRESSION verify_v01 rc=0、PASS 7 / SKIP 1 / FAIL 0，与 expected=(7,1,0) 精确一致——两处修复之一完整闭环。
- prior closeout 守卫失败：Windows 实际前置失败集合为 **4 项**，豆包硬编码预期仅 3 项，缺 `Windows 33 CHECK claim requires correction`。根因独立查明：内层 `wb-append-closeout-review.py` 在 Windows 下 main 重放 non_probe=29 且 linux_only=0（"Linux CHECK equals stored output" 检查名只由 Linux 分支产出），其 `len(linux_only) == 4` 断言必然 FAIL；result.md §5 申报"只能出现上述三项已知平台失败"被本机实跑证伪。
- 四套回归 Windows 复跑全 rc=0：apply 9/9、dns 9/9、realcheck 5/5、verify_v01 PASS 7/SKIP 1/FAIL 0（`results/evidence/2026-12-19-workbuddy-recount-replay-guard-windows-regressions.txt`，46 行，LF SHA-256 `7934711a502ecbe65d31e1f07c4566eebd4bff51e624129cc1c668c94bc50796`）。
- 申报哈希 5/5 独立复算逐字一致；任务头单块原地 done、锁已释放；Linux 输出零回归由新旧 66 行文件哈希相同（均 ea9cb01b…）直接证明；diff 范围干净（仅授权脚本 + 交付/看板文件）。

### 评分依据

- 完成度 7/10：两处守卫均已落地、Linux 25/25 零回归实证；但任务核心目标"Windows 双绿"未达成——prior closeout 守卫按现实现 Windows 复跑必败，需返工后才可能双绿。
- 正确性 7/10：verify_v01 守卫正确且本机实证；prior closeout 守卫结构（rc + 名称序列 + 失败集比较）合理，但预期失败集 3≠实际 4，静态推算漏第 4 项机制；自评"正确性 10/10"被 Windows 实跑证伪。
- 证据质量 3/5：哈希/零回归/留白披露均实；扣分：离线夹具 9/9 全为源码锚点，未覆盖行为级预测（恰漏真实错处）；`PRIOR_CLOSEOUT_WINDOWS_GUARD … expected_failures={prior_failed}` 把**实际**失败打印成 expected_failures 标签，易误导后续排障。
- 合规 10/10：范围干净、不倒改历史、留白如实、无真实系统操作。

### 返工点

1. `expected_failures` 补第 4 项 `Windows 33 CHECK claim requires correction`，附根因注释（Windows 下 main 重放 linux_only=0 → 内层 `len(linux_only)==4` 必 FAIL）；同步更新离线夹具覆盖该机制。
2. 修正误导打印：`expected_failures={prior_failed}` 改为 actual/expected 分开打印并比较。
3. result.md 补更正注记：§5"只能三项"申报与 §2.1 描述按 Windows 实跑更正（纯追加，不倒改）。
4. 返工后由 WorkBuddy 下一轮 Windows 复跑确认 rc=0、25/25 PASS 双绿。

### 观察项（不计扣）

- 内层 `wb-append-closeout-review.py` 自身 `len(linux_only)==4` 属平台盲断言——"断言禁平台隐式差异"同坑第 5 发；该脚本为哈希锁定历史证据，按既有约定由外层守卫吸收，不返工历史件。
- result.md §5 预先写明"若子进程失败集合不同，外层会按设计失败，需保留原始输出继续修正"，迭代路径披露诚实，本次失败集合差异正是该预案覆盖的情形。
