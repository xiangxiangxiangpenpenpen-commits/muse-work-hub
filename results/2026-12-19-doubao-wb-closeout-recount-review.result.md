# WorkBuddy 33→29 计数更正轮第三方复核结果

来源任务：`tasks/2026-12-19-doubao-wb-closeout-recount-review.md`

## 1. 方法与总结果

固定更正轮提交 `f21db19`、上一轮交付 `5c8e715`，并只读引用更早固定提交 `96171a1`、`e6db3d0`、`425e4ef`。在两个临时 detached 工作树中离线复放，未用当前认领工作树反推历史。

新重放器：`results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py`；输出为同前缀 `.txt`。本机结果：**rc=0、25/25 CHECK PASS、failures=0**。

## 2. Windows 原始输出与 33→29 计数

入库文件 `results/evidence/2026-12-19-workbuddy-closeout-windows-recount.txt`：

- **115 行**，LF SHA-256 `ea7947f9345d6b661b5b66bc688087830ab38b0e2cddb21640667802a977983e`，复算一致。
- 平台字段为 **Windows / Python 3.13.14**；全部实际 CHECK 为 **41 = 非探针 29 + T/X 探针 12**，均 PASS；`linux_only=0`、存储输出比较 SKIP=4、WORKTREE_CLEANUP=4。
- 四条 direct verify 均为 **actual=(7,1,0)、expected=(7,1,0)、platform=Windows**。
- Linux 入库输出为 **45 = 非探针 33 + 探针 12**，含四条 Linux-only CHECK 和四次清理。剔除这四条后，检查名称序列与 Windows 41 条逐项一致，精确满足 **45−4=41、33−4=29**。
- 完整输出以 `WB_APPEND_RULE_REVIEWS_REPLAY PASS · failures=0` 结束，且源码为 `sys.exit(1 if failures else 0)`，因此所申报 rc=0 与完整终局自洽。

**留白：**本轮没有在 Windows 重开进程，只能核验入库证据的内部一致性、固定源码退出逻辑及跨平台计数关系，不能把它表述为第三方 Windows 原生实跑或外部独立复原进程 rc。

## 3. 更正注记纯追加与内容

- `5c8e715→f21db19` 对目标评审的 numstat 为 **4/0**；LF 归一化后父版本字节是当前版本完整前缀，原段零删除、零倒改。
- 注记明确承认 33/33 失实、改为 **29/29**，写明 all_CHECK=41、linux_only=0、根因、原始输出路径、115 行、LF 哈希和 rc=0，均与入库证据一致。
- 对更正工作本身第三方评 **PASS 40/40**：上轮返工要求的“计数口径注记 + 原始输出 + LF 哈希”三项齐全，无新增返工点。

## 4. 对 closeout 交付的 40 分评审是否放水

WorkBuddy 对上一轮交付的独立段本身为 **16/0 纯追加**，五项声明逐项核对如下：

| 声明 | 第三方核验 |
|---|---|
| Windows 实测证实 29 项并入库原始终局 | 证据哈希、平台、41/29/12、4 条 SKIP 和 rc 退出逻辑全部自洽；原生实跑仍按授权留白。 |
| 上轮新证据哈希 2/2 | 重放器 **222 行** `58090cc42d261c22a17aec032628d2805b96c37fec5347e6d9bce399f01548bc`；输出 **54 行** `b55f8358b24fabe43b7b31a8cdf8d4bf0d1a4394a7822190169083df154f75a7`，均一致。 |
| 脚本逐行审与双快照 | 上轮重放器固定提交复跑 **17/17 PASS、输出逐字一致**；固定看板分别为 **98/69/26** 与 **99/70/25**，时点口径正确。 |
| 纯追加与范围 | 原两份目标 review 各 **15/0**，WorkBuddy 原独立段 **18/0**；上轮交付精确 **9 路径**，本轮更正提交精确 **6 路径**。 |
| done、锁释放、repo-doctor | 固定上轮提交任务头 done、claimed_by=null、锁不存在；repo-doctor **98 任务、确定问题 0、rc=0**。 |

对这份 WorkBuddy 独立评审本身第三方评 **PASS 40/40**。其给上一轮交付 40 分有五项证据支撑，且关键 Windows 留白已由独立方补齐，**不构成放水**；原自评 39 分保留，不倒改。

## 5. 四套 Linux 回归与边界

- apply：rc=0，**9/9**；DNS：rc=0，**9/9**；realcheck：rc=0，**5/5**。
- verify_v01：rc=0，Linux **PASS 8 / SKIP 0 / FAIL 0**。
- 两个固定快照 repo-doctor 均 rc=0、确定问题 0；临时工作树清理 rc 全为 0。
- 未修改 WorkBuddy 原文、总重放器、既有证据、agent-hub、us-env 实现或 design；未联网、未申请 API key，未重开 GAP-1/2、沙箱路线或真机验收。

## 6. 本轮新证据

- 重放器：**288 行**，LF SHA-256 `fbcc394487e56ea948d5da22b065075528e479aacf58ae429b762b7baea01e14`。
- 输出：**66 行**，LF SHA-256 `ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c`。
- 两份目标 review 均已追加精确 `## 独立评审`、第三方署名和段内 VERDICT，第三方评分均为 **PASS 40/40**。

## 7. 最终仓库检查

- 完成时点：**2026-12-19T05:39:14+08:00**；任务首块 front-matter 为 done、claimed_by=null，认领锁已删除。
- 第三方重放器第二次复跑与入库 66 行输出逐字一致；两份目标 review 的本轮追加均为 **12/0**，Git 父版本字节均为当前版本完整前缀。
- 看板：**99 任务 / 独立评审完成 70 / 待独立评审 26**；待评审数较派单快照增加 1，是本任务自评入库的正常状态。
- 完整暂存快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 99 · 确定问题 0 · 需 Muse 判断 57 · 工具限制 0，rc=0**；`git diff --cached --check` 通过。
- 主交付暂存范围共 10 个路径：本任务新 result/review、两份新证据、两份目标 review 纯追加、任务头与锁、INDEX、status.html；总重放器和既有证据不在差异中。
