# 结果：recount 重放器平台守卫修复

来源任务：`tasks/2026-12-19-doubao-recount-replay-guard.md`；认领提交：`256699a`。

## 1. 独立评审问题确认

WorkBuddy 对上一轮交付给出独立 **PASS 39/40**，其 Windows 原始输出为 **67 行**，LF SHA-256 为 `a9ed8044bf0ce36d92c3cb15bf5b86695a5ee536e54fab6d3c81ffc47b080ec1`。外层重放器实际 rc=1、failures=2，失败项准确对应：

1. `prior closeout replay 17/17 exact` 把 Linux 存档逐字相等当作跨平台条件；
2. `regression verify_v01` 把 Linux 的 `PASS 8 / SKIP 0 / FAIL 0` 写死，未接受 Windows 已知的 tkinter SKIP 口径 `PASS 7 / SKIP 1 / FAIL 0`。

其余 23 项核心核验通过。本轮只修改任务指定的 `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py`，未倒改独立评审、Windows 原始输出或任何历史证据。

## 2. 两处最小修复

### 2.1 前置 closeout 重放断言

- **Linux 分支完全保留原条件**：rc=0、17 项 CHECK 全 PASS、终局 failures=0，并与 Linux 存档逐字相等。
- **Windows 分支显式核验前置脚本的实际平台差异**：只接受 rc=1、17 项 CHECK 名称序列与 Linux 存档一致、失败项精确等于 `main rc0 and every emitted CHECK passes`、`main output exact match`、`regression verify_v01` 三项，以及前置终局 failures=3。
- Windows 不再做 Linux 全文逐字比较，输出明确标记 `PRIOR_CLOSEOUT_STORED_COMPARISON=SKIP`；同时打印实际失败项。 rc、名称序列、失败项数量或名称任一不符都会使外层对应 CHECK 失败，不是静默放行。
- 其它平台明确不放行。前置脚本本体未修改，本轮修复的是外层重放器对它的平台判定。

### 2.2 verify_v01 平台口径

沿用 sandbox-replay-v2 的守卫方式，新增 `expected_verify_v01` 与 `parse_verify_v01`：Windows 期望 **(7,1,0)**，Linux 期望 **(8,0,0)**，其它平台返回 None 并失败；两种平台均要求 FAIL=0、进程 rc=0 且输出含“无 FAIL”。Windows/其它平台会打印 actual、expected 与 platform，Linux 不增加输出。

## 3. 本机实测与零回归

| 验证 | 实际结果 |
|---|---|
| Python AST 解析 | PASS |
| 平台守卫离线夹具 | **9/9 PASS**；覆盖双平台汇总、其它平台拒绝、 malformed 输入、FAIL 拒绝及 Windows rc/名称/失败项守卫源码锚点 |
| 修复后总重放器（Linux） | **25/25 CHECK PASS，rc=0，failures=0** |
| Linux 输出零回归 | 新输出与原 66 行存档**逐字一致**，`cmp` 返回相同 |
| apply selftest | **9/9，rc=0** |
| dns selftest | **9/9，rc=0** |
| realcheck selftest | **5/5，rc=0** |
| verify_v01（Linux） | **PASS 8 / SKIP 0 / FAIL 0，rc=0** |

夹具只验证纯函数和源码守卫，不冒充 Windows 实跑。四套直接回归均在本任务修改后的当前工作树执行，输出已入库。

## 4. 证据及 LF 哈希

以下 SHA-256 均在 CRLF/CR→LF 归一化后计算：

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py` | 339 | `b36649591244837f8b6d79990fbe8e700f9b3cee53d6e1ff716272fc4f2fc447` |
| 原存档 `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.txt` | 66 | `ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c` |
| `results/evidence/2026-12-19-doubao-recount-replay-guard-linux.txt` | 66 | `ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c` |
| `results/evidence/2026-12-19-doubao-recount-replay-guard-linux-regressions.txt` | 59 | `c6a5f55a4935710845ed42888b0407773f0ec72bf1113a3f9d305c2031122f0f` |
| `results/evidence/2026-12-19-doubao-recount-replay-guard-fixtures.txt` | 12 | `2a47816330808f833c45194591f21b2a5d09f5fe905fc275e618d96b7df03791` |

新旧 Linux 重放输出哈希相同是有意的零回归证据；原存档文件本身未修改。

## 5. Windows 留白与独立复验方式

本 Linux 主机没有 Windows/PowerShell 实跑通道，**Windows 双绿尚未由本轮声明完成**。请 WorkBuddy 在 Windows 仓库根运行：

`python results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py`

预期由独立实跑确认外层 rc=0、25/25 CHECK PASS；其中前置 closeout 子进程仍应显示 rc=1，且只能出现上述三项已知平台失败。另复跑 apply、dns、realcheck、verify_v01，Windows verify_v01 应为 **PASS 7 / SKIP 1 / FAIL 0**。若子进程失败集合不同，外层会按设计失败，需保留原始输出继续修正。

本轮未执行真实 apply/restore，未改 agent-hub/、us-env/ 实现或 design/，未申请/填写 API key，证据重放与回归均为离线 dry-run/selftest。

## 6. 最终仓库检查

- 完成时点：**2026-12-19T06:29:51+08:00**；任务首块 front-matter 已原地置为 done、claimed_by=null，认领锁已删除，没有第二 front-matter。
- 看板：**100 任务 / 独立评审完成 71 / 待独立评审 26**；本任务为待独立评审，self PASS 39/40。
- 完整暂存快照运行 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 100 · 确定问题 0 · 需 Muse 判断 57 · 工具限制 0，rc=0**；`git diff --cached --check` 通过。
- 主交付暂存范围共 10 个路径：指定脚本、本任务 result/review、三份新证据、任务头与锁、INDEX、status.html。WorkBuddy 评审、67 行 Windows 原始输出、原 66 行 Linux 存档及所有既有证据均无差异。

## 更正注记（2026-12-19，recount-guard-failset）

- WorkBuddy 后续 Windows 原生复跑证实：前置 closeout 子进程实际失败为 **4 项**，不是本结果 §2.1、§5 原先申报的 3 项。遗漏项为 `Windows 33 CHECK claim requires correction`。
- 根因：Windows 下总重放器不产出四条 `Linux CHECK equals stored output`，所以内层 `linux_only=0`，其 `len(linux_only)==4` 断言必失败。依据为 WorkBuddy 70 行原始输出 `results/evidence/2026-12-19-workbuddy-recount-replay-guard-windows-rerun.txt`，LF SHA-256 `3eddb74da45ff7b9447bc338c129c617b5765531d26b84119ba93fb40a026846`，并结合内层脚本源码分析。
- 原始输出还显示实际失败名带 `CHECK ` 前缀；返工已把实际与预期统一为无前缀名称域，并分开打印 actual/expected，避免名称域不一致造成误判。
- 本注记为纯追加；原自评 **39/40** 与 WorkBuddy 独立 **FAIL 27/40** 均不倒改。修复和复验见 `results/2026-12-19-doubao-recount-guard-failset.result.md`。
