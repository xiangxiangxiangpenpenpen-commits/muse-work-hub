# 结果：recount Windows 守卫失败集修正

来源任务：`tasks/2026-12-19-doubao-recount-guard-failset.md`；认领提交：`29ff098`。

## 1. Windows 实测根因确认

WorkBuddy 对上一修复轮的独立评审为 **FAIL 27/40**。其 Windows 原始输出 **70 行**，LF SHA-256 `3eddb74da45ff7b9447bc338c129c617b5765531d26b84119ba93fb40a026846`，证实外层 rc=1、failures=1，verify_v01 守卫已通过，但 prior closeout 守卫仍失败。

前置 closeout 子进程在 Windows 的实际失败集为四项：

1. `main rc0 and every emitted CHECK passes`；
2. `main output exact match`；
3. `Windows 33 CHECK claim requires correction`；
4. `regression verify_v01`。

第三项的行为根因是：Windows 不产出四条 `Linux CHECK equals stored output`，所以内层 `linux_only=0`，`len(linux_only)==4` 必为假。另一个从原始输出直接可见的问题是，实际失败名带 `CHECK ` 前缀，而旧预期列表没有该前缀；即使只补第三项，名称域不一致仍会导致比较失败。本轮同时修正这两处。

## 2. 最小修复

- `expected_failures` 补入 `Windows 33 CHECK claim requires correction`，注释记录 WorkBuddy Windows 实跑与内层源码共同指出的 `linux_only=0` 根因。
- 新增 `failed_check_names`，统一剥除 `CHECK ` 前缀及 PASS/FAIL 状态；实际与预期失败列表现在处于同一名称域。
- Windows 前置终局条件由 failures=3 更正为 **failures=4**；仍要求 rc=1、17 项 CHECK 名称序列不变、失败集合及顺序精确一致。
- 误导打印拆为 `PRIOR_CLOSEOUT_ACTUAL_FAILURES` 与 `PRIOR_CLOSEOUT_EXPECTED_FAILURES`，不再把 actual 标成 expected。
- Linux 分支未改，仍要求 rc=0、17/17 PASS、终局 failures=0 和全文逐字相等；其它平台仍不放行。

## 3. 行为级夹具与 Linux 零回归

新增可执行夹具 `results/evidence/2026-12-19-doubao-recount-guard-failset-fixtures.py`，从目标脚本 AST 加载真实辅助函数，不复制一套替代实现。

| 验证 | 实际结果 |
|---|---|
| 夹具 01–09 | verify_v01 双平台、非法输入、FAIL 拒绝及源码锚点全部 PASS |
| **FIXTURE 10** | 行为构造 Linux **45/33/4**、Windows **41/29/0**，证明 `linux_only` 由实际平台分支产出 |
| **FIXTURE 11** | 将真实 `parse_main` 结果代入内层谓词：Windows 第四项必 FAIL，换回 Linux 计数则通过 |
| **FIXTURE 12** | 带 `CHECK ` 前缀的实际失败行归一化后与四项预期完全一致 |
| **FIXTURE 13** | 缺第四项或调换顺序都会被拒绝 |
| 夹具总计 | **13/13 PASS，rc=0**；新增行为级用例续号 10–13 |
| 修复后总重放器（Linux） | **25/25 CHECK PASS，rc=0，failures=0** |
| Linux 输出零回归 | 新 66 行输出与原存档**逐字一致**，LF 哈希相同 |
| 重放器内四套固定快照回归 | apply 9/9、dns 9/9、realcheck 5/5、verify_v01 Linux 8/0/0，均 rc=0 |

夹具是离线行为测试，不冒充 Windows 原生执行；Windows 最终双绿仍由 WorkBuddy 下轮确认。

## 4. 历史结果更正与禁改范围

上一轮 `results/2026-12-19-doubao-recount-replay-guard.result.md` 已**纯追加 7/0**“更正注记”：明确 §2.1/§5 的三项申报按 Windows 实跑更正为四项，写入 70 行证据哈希及 `linux_only=0` 根因，并补充名称域修正。Git 父版本字节仍为当前版本完整前缀。

原自评 **39/40**、WorkBuddy 独立 **FAIL 27/40** 及所有历史评审段均未倒改；70 行 Windows 原始输出、46 行 Windows 回归输出、旧夹具、原 66 行 Linux 存档均未修改。未改 agent-hub/、us-env/ 实现或 design/，未执行真实 apply/restore。

## 5. 证据及 LF 哈希

以下 SHA-256 均在 CRLF/CR→LF 归一化后计算：

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py` | 348 | `b83cb53155822eb6cb36549c884b85b081ea7b869c976f7874d98ec30e9466e3` |
| `results/evidence/2026-12-19-doubao-recount-guard-failset-fixtures.py` | 101 | `52ec2f2ff8fcd08c1dee2312dc992b13e6da9dff77fc87ad541a8892c9397a23` |
| `results/evidence/2026-12-19-doubao-recount-guard-failset-fixtures.txt` | 17 | `c799948cd0fc77d0faa90a769f4ef3fabd8862f70846636df30303908b718b57` |
| `results/evidence/2026-12-19-doubao-recount-guard-failset-linux.txt` | 66 | `ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c` |
| 原存档 `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.txt` | 66 | `ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c` |

## 6. Windows 留白与复验方式

本 Linux 主机未执行 Windows 进程。请 WorkBuddy 在 Windows 仓库根运行：

`python results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py`

预期外层 **rc=0、25/25 CHECK PASS**；前置子进程仍应为 rc=1，但只允许上述四项失败并以 failures=4 结束，actual/expected 应分别打印且完全一致。若名称、顺序、数量或 rc 任一不符，外层会失败而非静默放行。Windows 原生结果未在本轮提前申报。

## 7. 最终仓库检查

- 完成时点：**2026-12-19T07:27:43+08:00**；任务首块 front-matter 已原地置为 done、claimed_by=null，认领锁已删除，未追加第二块。
- 看板：**101 任务 / 独立评审完成 71 / 待独立评审 26**；本任务 self PASS 39/40，等待独立评审。
- 完整暂存快照运行 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 101 · 确定问题 0 · 需 Muse 判断 57 · 工具限制 0，rc=0**；`git diff --cached --check` 通过。
- 主交付暂存范围共 11 个路径：指定脚本、上一轮 result 的 7/0 纯追加更正、本任务 result/review、三份新证据、任务头与锁、INDEX、status.html；历史评审与既有证据无差异。
