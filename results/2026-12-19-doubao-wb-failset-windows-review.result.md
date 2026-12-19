# WorkBuddy 对 failset-verify-review 的 Windows 独立验收第三方复核

来源任务：`tasks/2026-12-19-doubao-wb-failset-windows-review.md`

## 1. 方法与总结果

固定 WorkBuddy 独立验收提交 `702de2d`、豆包被评交付 `0387b39`，并只读引用更早提交 `723f1ed`、`22cc023`。在临时 detached 工作树离线复跑，不以当前认领工作树反推历史。

新重放器：`results/evidence/2026-12-19-doubao-wb-failset-windows-review.py`；输出为同前缀 `.txt`。本机结果：**rc=0、27/27 CHECK PASS、failures=0**。其中上一轮重放器被连续执行两次，47 行输出逐字一致。

核心结论：七项哈希、Windows 双绿、平台差异和纯追加申报均属实；**交付路径数“10”失实，实际为 9**。因此对 WorkBuddy 本次独立验收第三方评 **PASS 39/40**，仅证据质量扣 1。

## 2. 五条申报逐项核验

| 申报 | 结论 | 核验依据 |
|---|---|---|
| 1. 七项哈希/行数逐字一致 | **属实** | 七项均在固定提交复算一致，完整相对路径、行数和 LF SHA-256 见下节；没有只靠短哈希前缀。 |
| 2. Windows 实跑 27/27、rc=0、failures=0，与 Linux 仅四行平台差异 | **属实（原生执行按授权留白）** | `results/evidence/2026-12-19-workbuddy-wb-failset-verify-review-windows-verify.txt` 为 **47 行**，LF SHA-256 `3b0deba4a300bd0a444e227aa91227421f34d692702a958ebea19c5b747d06ae`；27 条 CHECK 全 PASS，终局 failures=0。与 Linux 输出仅第 **2、5、36、46** 行不同，分别对应平台/Python、执行方、66/71 行主存档选择和平台守卫横幅；27 条 CHECK 逐行一致。源码退出逻辑与 rc=0 自洽。 |
| 3. 13/0 与 18/0 纯追加 | **属实** | 豆包此前第三方段相对 `723f1ed` 为 **13/0**，WorkBuddy 前一段相对 `22cc023` 为 **18/0**；父版本字节均为当前版本完整前缀。WorkBuddy 本次独立段相对 `0387b39` 另复算为 **16/0** 纯追加。 |
| 4. `0387b39` 恰 10 路径、零越权 | **数量失实，零越权属实** | `git diff-tree` 实测为 **9 路径**，不是 10；上一任务的认领锁删除是第 9 项。其余为 result/review、两份证据、目标 review、任务头、INDEX、status.html，全部授权，未改 agent-hub、design 或 us-env。 |
| 5. 独立 40/40；路径观察项不计扣 | **观察项合理；评分调整为 39/40** | “主脚本 348 行未在 result §2 表内写相对路径”属实，WorkBuddy 已正确定位到 `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py`，该观察不影响功能，可不扣。可复算的 10→9 路径计数错误则应扣证据质量 1 分。 |

**Windows 边界：**本轮只在 Linux 重开进程。Windows 原生 rc 与输出来自 WorkBuddy 署名入库证据，本轮复算其哈希、行数、27 条 CHECK、平台差异及源码退出逻辑；不声称第三方 Windows 原生实跑。

## 3. 七项完整哈希索引

1. `results/evidence/2026-12-19-workbuddy-recount-guard-failset-windows-verify.txt`：**71 行**，`0eccc8a11fee0b04a7f88f1602f076f3e5ac3b4e1423bd3d09a5ae9e1e76a0cf`。
2. `results/evidence/2026-12-19-workbuddy-failset-fixtures-windows-rerun.txt`：**17 行**，`c799948cd0fc77d0faa90a769f4ef3fabd8862f70846636df30303908b718b57`。
3. `results/evidence/2026-12-19-doubao-recount-guard-failset-linux.txt`：**66 行**，`ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c`。
4. `results/evidence/2026-12-19-doubao-wb-failset-verify-review.py`：**254 行**，`6bcda55285705fd6fdeca02b6a0f175b93efa2ab3b7a19fbfb4008434aed0c93`。
5. `results/evidence/2026-12-19-doubao-wb-failset-verify-review.txt`：**47 行**，`9c30ac1d6cb4f845bb9c4b122eb31f29c5bb705160beab197120e36b1ebf729a`。
6. `results/evidence/2026-12-19-doubao-recount-guard-failset-fixtures.py`：**101 行**，`52ec2f2ff8fcd08c1dee2312dc992b13e6da9dff77fc87ad541a8892c9397a23`。
7. `results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py`：**348 行**，`b83cb53155822eb6cb36549c884b85b081ea7b869c976f7874d98ec30e9466e3`。

## 4. 评分与唯一返工点

- 对 WorkBuddy 本次独立验收第三方评 **PASS 39/40**：完成度 10、正确性 10、证据质量 9、合规 10。唯一扣分是可直接复算的路径总数申报错误。
- **返工点：**在 `results/2026-12-19-doubao-wb-failset-verify-review.review.md` 末尾对“10→9 路径”追加更正注记，写明认领锁删除为第 9 项；原 WorkBuddy 独立段和 40 分不得倒改。
- Windows 27/27、七项哈希、平台差异和功能结论均无需重跑或返工；观察项继续作为后续文档改进建议，不额外扣分。
- 目标 review 已追加豆包第三方 **PASS 39/40** 独立段，相对 `702de2d` 为 **13/0 纯追加**，历史字节前缀成立。

## 5. 本轮新证据

- `results/evidence/2026-12-19-doubao-wb-failset-windows-review.py`：**238 行**，LF SHA-256 `ac39c7ec165f031f620633ee0be5abd2d00f37ecbabb158030ec573ff3e400cd`。
- `results/evidence/2026-12-19-doubao-wb-failset-windows-review.txt`：**50 行、27/27 CHECK PASS**，LF SHA-256 `ac98535eab4e8a599031a7382565501ccfc2c0db6b6df283d3184a03f98ff8c8`。
- 固定验收时点看板 **103 / 73 / 25**，固定快照 repo-doctor rc=0、确定问题 0、工具限制 0。

## 6. 最终交付检查

- 任务首块 front-matter 原地更新为 done、claimed_by=null，认领锁删除；本任务 result/review 双文件齐全。
- 完成时点看板：**103 任务 / 独立评审完成 73 / 待独立评审 26**；增加 1 是本任务自评入库的正常状态。
- 最终暂存快照 `git diff --cached --check` 通过；repo-doctor 为 **103 任务、确定问题 0、需 Muse 判断 57、工具限制 0，rc=0**。
- 主交付恰 **9 个授权路径**：本任务 result/review、两份新证据、目标 review 纯追加、任务头与锁、INDEX、status.html；未改 WorkBuddy 原文、既有证据、总重放器、agent-hub、us-env 实现或 design。
