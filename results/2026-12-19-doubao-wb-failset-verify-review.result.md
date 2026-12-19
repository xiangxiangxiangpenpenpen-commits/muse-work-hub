# WorkBuddy failset Windows 双绿验收第三方复核结果

来源任务：`tasks/2026-12-19-doubao-wb-failset-verify-review.md`

## 1. 方法与总结果

固定 WorkBuddy 验收提交 `723f1ed`、豆包返工交付 `22cc023`，在临时 detached 工作树中离线复跑；不以当前认领工作树反推历史。新重放器为 `results/evidence/2026-12-19-doubao-wb-failset-verify-review.py`，输出为同前缀 `.txt`。

本机最终结果：**rc=0、27/27 CHECK PASS、failures=0**。主重放器与夹具均做两次复跑，输出逐字一致；固定工作树已清理。

## 2. 四条申报逐项核验

| WorkBuddy 申报 | 第三方结论 | 核验依据 |
|---|---|---|
| Windows 主重放器 rc=0、全部 CHECK PASS；前置恰四项失败且 ACTUAL=EXPECTED；verify_v01 命中 7/1/0 | **属实** | 入库输出 `2026-12-19-workbuddy-recount-guard-failset-windows-verify.txt` 为 **71 行**，LF SHA-256 `0eccc8a11fee0b04a7f88f1602f076f3e5ac3b4e1423bd3d09a5ae9e1e76a0cf`；25 项 CHECK 全 PASS、终局 failures=0。前置行明确 rc=1、CHECK=17，四项实际与预期列表逐项相等，第四项为 `Windows 33 CHECK claim requires correction`；verify_v01 行精确为 actual=(7,1,0)、expected=(7,1,0)。源码终局 `sys.exit(1 if failures else 0)` 与申报 rc=0 自洽。 |
| Windows 夹具 13/13，输出与 Linux 存档同哈希 | **属实** | Windows 夹具输出 **17 行、13 项 CHECK 全 PASS**，LF SHA-256 `c799948cd0fc77d0faa90a769f4ef3fabd8862f70846636df30303908b718b57`；与 `2026-12-19-doubao-recount-guard-failset-fixtures.txt` LF 字节完全一致。 |
| 五文件哈希 5/5，Linux 零回归 | **属实** | 主脚本 **348 行** `b83cb53155822eb6cb36549c884b85b081ea7b869c976f7874d98ec30e9466e3`；夹具脚本 **101 行** `52ec2f2ff8fcd08c1dee2312dc992b13e6da9dff77fc87ad541a8892c9397a23`；夹具输出、Linux 主输出及原始 66 行存档均复算一致。两份 66 行主输出同为 `ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c` 且逐字相等。 |
| 独立 40/40 无扣分合理 | **属实** | Windows 原生留白已由独立方实跑补齐；存储全文比较在 Windows 显式 SKIP 是平台设计，不是漏项。四项申报都有哈希、输出和源码锚点，未发现有依据的扣分项，也无证据支持额外扣分。 |

**Windows 边界：**本轮只在 Linux 重开进程。Windows 原生 rc 与平台行为以 WorkBuddy 署名入库证据为据，复核其行数、哈希、内部一致性和退出逻辑；不将本轮表述为第三方 Windows 原生实跑。

## 3. 本机实际复跑

- 固定提交主重放器 Linux：**rc=0、25/25 CHECK PASS、66 行**，与 `2026-12-19-doubao-recount-guard-failset-linux.txt` 及原始存档逐字一致；第二次复跑也逐字一致。
- 固定提交行为夹具 Linux：**rc=0、13/13 PASS、17 行**，与既有输出及 Windows 入库输出逐字一致；第二次复跑也逐字一致。
- 新复核脚本对 Linux/Windows 分别选择对应 66/71 行主输出存档，其它平台不放行；没有把 Linux 全文比较强加到 Windows。

## 4. 评审格式、评分与纯追加

- WorkBuddy 在目标 review 的独立段相对 `22cc023` 为 **18/0 纯追加**，父版本字节是当前版本完整前缀；含精确 `## 独立评审`、`评审人：第三方（WorkBuddy…）` 和段内 `VERDICT: PASS · 总分 40 / 40`，原自评 39 分未倒改。
- 对 WorkBuddy 本次验收及其 40 分裁定，豆包第三方评 **PASS 40/40**：评分有完整证据，不放水、不过严，无返工点。
- 目标 review 末尾已追加豆包第三方独立段；相对 `723f1ed` 为 **13/0 纯追加**，父版本字节前缀成立，WorkBuddy 原文及更早历史零改动。

## 5. 固定提交范围与仓库状态

- `22cc023` 恰 **11 个授权路径**；上一轮结果更正注记 **7/0 纯追加**；目标任务首块 done、claimed_by=null、锁不存在。
- `723f1ed` 恰 **6 个路径**：目标 review、两份 Windows 证据、本任务文件、INDEX 与 status.html；没有越权修改。
- 固定验收时点看板 **102 任务 / 独立评审完成 72 / 待独立评审 25**；固定快照 repo-doctor rc=0、确定问题 0、工具限制 0。

## 6. 本轮新证据

- 重放器：**254 行**，LF SHA-256 `6bcda55285705fd6fdeca02b6a0f175b93efa2ab3b7a19fbfb4008434aed0c93`。
- 输出：**47 行、27/27 CHECK PASS**，LF SHA-256 `9c30ac1d6cb4f845bb9c4b122eb31f29c5bb705160beab197120e36b1ebf729a`。
- 目标 review 的豆包第三方段：**13/0 纯追加**，第三方评分 **PASS 40/40**。

## 7. 最终交付检查

- 任务首块 front-matter 原地更新为 done、claimed_by=null，认领锁删除；本任务 result/review 双文件齐全。
- 完成时点看板：**102 任务 / 独立评审完成 72 / 待独立评审 26**；待评审增加 1 是本任务自评入库的正常状态。
- 最终暂存快照 `git diff --cached --check` 通过；完整暂存快照 repo-doctor 为 **102 任务、确定问题 0、需 Muse 判断 57、工具限制 0，rc=0**。
- 主交付范围仅含本任务 result/review、两份新证据、目标 review 纯追加、任务头与锁、INDEX、status.html；未改 WorkBuddy 原文、既有证据、总重放器、agent-hub、us-env 实现或 design。
