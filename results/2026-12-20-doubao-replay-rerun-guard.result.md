# 结果：重放器重跑段平台守卫返工

- 任务：`2026-12-20-doubao-replay-rerun-guard`
- 返工对象：上一任务交付的 201 行交叉复核重放器，固定旧提交 `90c09e1`
- 返工依据：WorkBuddy 01:05 Windows 原生独立验收，固定评审提交 `613035a`
- 本轮环境：Linux；仅执行 dry-run/selftest 与静态证据核验
- 结论：五项平台盲断言已修复，四项边界夹具齐全；Linux 原 37 项 CHECK 逐项不变，修复后 **41/41 CHECK PASS**。Windows 原生双绿由 WorkBuddy 下轮补齐。

## 1. 独立评审指认成立

WorkBuddy 入库的 Windows 原生输出为 **68 行**，LF SHA-256：`8f0c368067ff78de22de9ff851124c078a6f2e167c636a7c64643f94f5098ef8`。

旧脚本 rc=1、failures=5，其余 **32 项 CHECK 全 PASS**。失败集中在外层重跑段：Windows 实际产生 `WINDOWS_REGRESSION` 和 verify_v01 7/1/0，却被无条件要求等于 Linux 75 行存档及 Linux 8/0/0。WorkBuddy 另行直跑内部 429 行重放器为 rc=0，且输出与既有 Windows 75 行存档逐字一致，证明实质链路健康，问题仅在外层断言。

## 2. 修复规则

重放器仍在原路径，行数由 **201 → 247**；新 LF SHA-256：`1fee0f5976a1cb18bb4446aaa505f2e96a095577a97bee90d8114729fdddc450`。

| 项目 | Linux | Windows | 其它平台 |
|---|---|---|---|
| 重跑存档 | 必须等于 Linux 75 行存档 | 必须等于 Windows 75 行存档 | 显式 SKIP 并计失败 |
| 套件行 | `LINUX_REGRESSION` | `WINDOWS_REGRESSION` | 不静默放行 |
| verify_v01 | PASS 8 / SKIP 0 / FAIL 0 | PASS 7 / SKIP 1 / FAIL 0 | 显式拒绝 |
| apply / dns / realcheck | 9/9、9/9、5/5，均 rc=0 | 同计数，均 rc=0 | 显式拒绝 |

匹配限定为原生重跑段的 `rc=0 lines=` 行，避免 Windows 75 行证据内较早的申报行造成重复匹配。

## 3. 四项合成边界夹具

| 夹具 | 本轮 Linux 执行结果 |
|---|---|
| Windows 存档及 7/1/0 正例命中 | PASS |
| Linux 存档及 8/0/0 正例命中 | PASS |
| Darwin 等其它平台返回 None，实际路径显式 SKIP 且不放行 | PASS |
| 存档与计数篡改在 Windows、Linux 均拒绝 | PASS |

夹具直接调用与真实重跑相同的存档及套件判定函数，不另写一套旁路逻辑。

## 4. Linux 零回归与确定性

- 修复后连续两次运行均 rc=0，72 行输出逐字一致。
- 全部 **41/41 CHECK PASS**，新增 4 项均为 fixture。
- 过滤四项 fixture 后，其余 **68 行与旧 Linux 输出逐行一致**；原 37 项 CHECK 名称、顺序、期望值和 PASS 结果完全不变。
- 内部哈希锁定的 429 行重放器 rc=0，75 行输出仍与 Linux 存档逐字一致；apply 9/9、dns 9/9、realcheck 5/5、verify_v01 8/0/0 均未劣化。
- 新 Linux 输出：`results/evidence/2026-12-20-doubao-replay-rerun-guard-linux.txt`
  - **72 行**
  - LF SHA-256：`2e6455c944c442acceed81068e5507bb7b026ea8471d38b3ad95e54ec32eebea`

旧 68 行 Linux 输出、Windows 失败证据、上一任务自评和 WorkBuddy 独立评审均未修改。

## 5. 历史追加与验证边界

上一任务结果文件仅追加“返工落实”段，未倒改原交付记录。本任务没有修改业务实现、design、agent-hub 或其它重放器。

Windows 原生双绿由 WorkBuddy 下轮独立复跑确认；本轮只证明 Linux rc=0、41/41 CHECK PASS、原输出不变及夹具方向正确，不预写 Windows rc=0 或 failures=0。所有业务套件均为 dry-run/selftest，未执行真实系统变更。
