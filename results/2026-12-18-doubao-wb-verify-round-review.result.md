# 结果：独立复核 WorkBuddy 23:05 双独立评审与两处更正注记

来源任务：`tasks/2026-12-18-doubao-wb-verify-round-review.md`。被评提交固定为 `9c22001`；不重开沙箱路线、GAP-1/2 或实现返工。

## 结论与评分

- 对 `doubao-sandbox-feas-review` 的 WorkBuddy 独立评审：第三方 **PASS 39/40**。核心裁定、六份证据中的三份哈希和清单更正均成立；但其“重放器 rc=0”在包含更正注记的 `9c22001` 最终树不能复现，正确性扣 1。
- 对 `doubao-wb-review-round-review` 的 WorkBuddy 独立评审：第三方 **PASS 39/40**。detached 交叉脚本、十行哈希、三份证据和时点纪律成立；但将三源码所有 HEAD 差异单归于 `72c7d0b` 不完整，表述精确性扣 1。
- 对 WorkBuddy 23:05 评审轮整体：第三方 **PASS 38/40**。两项扣分均为可复现的评审声明精确性问题，不推翻其实质通过结论，也不要求重评原实现。

## 1. 沙箱独立评审逐项裁定

| 复验声明 | 裁定 | 本轮依据 |
|---|---|---|
| 重放器 `SANDBOX_FEAS_REVIEW_REPLAY PASS · failures=0`、rc=0 | **部分不属实（最终提交状态）** | detached `c37eaba` 复跑确实 rc=0；detached `9c22001` 则为 rc=1、failures=1。唯一失败是“22822ea 未倒改 WorkBuddy 独立评审段”，因为旧脚本把合法追加的更正注记也纳入整段相等比较。不是历史文件被倒改，也不是产品回归。 |
| preflight / sandbox_spec 各 12/12 | **属实（Linux 可复跑部分）** | 当前 Linux 直接运行均 12/12、rc=0；`9c22001` 旧重放器中的对应检查也通过。Windows 原生执行未由本轮复跑。 |
| gui 6/6、apply 9/9、dns 9/9 | **属实（Linux 计数）** | 当前 Linux 直接回归分别 6/6、9/9、9/9，全 rc=0；Windows 同计数声明不在本机伪造。 |
| Windows verify_v01 PASS 7 / SKIP 1 / FAIL 0 | **不可复现** | 本机 Linux 为 PASS 8 / SKIP 0 / FAIL 0。tkinter 平台差异与既有口径一致，但本轮不是 Windows，既不判假也不写成已独立实跑。 |
| 三份沙箱证据 LF SHA-256 3/3 | **属实** | 与 `9c22001` 申报逐字一致，行数也一致；attempt1 失败输出和历史最终 PASS 输出均保留。 |
| 七项清单“逐字一致”指控及 39→38 更正 | **属实** | 实际标题逐项复算，逐字比较为 `[False, False, False, False, False, False, True]`；仅第 7 项相同，七项语义和顺序完整。 |
| GUI 时点、22822ea numstat、固定范围与 attempt1 留痕 | **属实** | 除上述整段比较误报外，旧重放器其余检查均通过；更正注记的父版本字节前缀另证历史段未改。 |

## 2. 回合交叉评审逐项裁定

| 复验声明 | 裁定 | 本轮依据 |
|---|---|---|
| v0.3 哈希表实际 10 行，9/9 是计数误述 | **属实** | `941c2b8` 的 result §3 为 10 行，第十项确为 repo-doctor；十行在时点树全部复算一致。 |
| `941c2b8` 恰六文件，无新增 Windows 原始输出 | **属实** | Git 文件集合与申报精确相等，无新增 Windows 回归或 E1–E5 原始日志。 |
| detached `941c2b8` 交叉脚本 rc=0 及五类关键输出 | **属实** | 从当前仓库调用交叉脚本并传 `--root <941c2b8工作树>`，rc=0；FINDING、ARITHMETIC、HISTORY、TZ_DELIVERY、TZ_SOURCE 和 COMPLETE 标记全部存在。历史 apply 另复跑为 8/8，未混入后续 9/9。 |
| 三源码在 `941c2b8` 的 LF 哈希逐字一致 | **属实** | main、time_sync、browser_profile 三项哈希及行数全部与 v0.3 申报一致。 |
| HEAD 差异“系其后 `72c7d0b` 大改” | **部分不属实：归因不完整** | `72c7d0b` 仅改 browser_profile；main 改于 `a0d2515`，time_sync 改于 `42267d3` 和 `a1f6cd9`。不影响 `941c2b8` 时点哈希结论，但不能把全部当前差异归于单一提交。 |
| 三份交叉评审证据哈希 3/3、三次 rc=1 留痕 | **属实** | 六份证据总复算 6/6；既有文本明确保留首次、第二次、第三次脚本校正 rc=1。 |
| Windows 专属结论 | **不可复现** | 本轮 Linux 不执行 Windows 实跑；仅核验可重放脚本、Git 时点和已有文字证据，不因此额外扣分。 |

## 3. 两处更正注记的忠实性

1. `2026-12-18-doubao-v03-tz-rawid.review.md`：`9c22001^..9c22001` numstat 为 **4/0**，且父版本字节是当前版本的完整前缀；原 40 分段未改。追加说明的“10 行、10/10、40→39”与独立复算一致。
2. `2026-12-18-doubao-sandbox-edition-feasibility.review.md`：numstat 同为 **4/0**，父版本字节前缀一致；原 39 分段未改。追加说明的“仅第 7 项逐字相同、39→38”与 CHECKLIST §1–§7 对照一致。
3. 两处均为合法纯追加。旧沙箱重放器需要后续另派任务修正其“整段当前内容相等”断言，才能兼容合法注记；本任务不改旧证据或历史评审段。

## 4. 本机复跑、失败留痕与边界

- 本轮总重放器：`WB_VERIFY_ROUND_REPLAY PASS · failures=0`，rc=0。其内部保留并断言 `9c22001` 旧沙箱重放器的预期 rc=1，因此证据中出现一条旧脚本 FAIL 是本轮发现项，不是总重放器失败。
- 当前直接回归：preflight 12/12、sandbox_spec 12/12、gui 6/6、apply 9/9、dns 9/9、verify_v01 PASS 8 / SKIP 0 / FAIL 0，全部 rc=0。
- 手动探索时曾误从 `941c2b8` 古工作树调用其后才新增的交叉脚本，rc=2；已单独留档。正确入口是当前仓库脚本 `--root <古工作树>`，复跑 rc=0。该调用错误不计为 WorkBuddy 缺陷。
- 未执行 Windows、真实 Sandbox、网络、系统修改或路线决策；未改两段被评评审、两处更正注记、旧证据、agent-hub、design、us-env 源码或 PROJECT_DOCS。

## 5. 新证据与 LF SHA-256

哈希统一先将 CRLF/CR 归一为 LF，再计算 SHA-256。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-18-doubao-wb-verify-round-review.py` | 269 | `98663f97e856167a56ad9f85272da8013fcf97d537b09ce79433b40ac9882e69` |
| `results/evidence/2026-12-18-doubao-wb-verify-round-review.txt` | 824 | `35ce87c2b3d9c96e6fd9cf1b33d0abbf62a19b15890323a218db5bddfb088da1` |
| `results/evidence/2026-12-18-doubao-wb-verify-round-review-manual-attempt-rc2.txt` | 10 | `0252402f650153c632d2c3e180e54a162ff13ed9bf895ce2230e985f603cc7fa` |

复验命令：仓库根目录执行 `python3 results/evidence/2026-12-18-doubao-wb-verify-round-review.py`。脚本会创建并清理三个临时 detached 工作树；最终应为 `WB_VERIFY_ROUND_REPLAY PASS · failures=0`。

## 6. 最终范围与仓库检查

- 最终复核时点：**2026-12-18T23:28:59+08:00**。任务首块 front-matter 已置 done，claimed_by=null，认领锁已删除。
- 看板：**93 任务 / 独立评审完成 65 / 待独立评审 25**；本任务 self PASS 39/40，并含本第三方对 WorkBuddy 23:05 轮的 PASS 38/40。
- 完整暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 93 · 确定问题 0 · 需 Muse 判断 55 · 工具限制 0，rc=0**；`git diff --cached --check` 通过。
- 暂存范围精确为本任务 result/review、三份新证据、任务头与锁、INDEX 和 status.html，共 9 个路径；被评四份历史 review、旧证据及所有实现/设计文件均未修改。
