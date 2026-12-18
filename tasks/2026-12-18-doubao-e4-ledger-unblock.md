---
status: done
assignee: doubao
claimed_by: null
estimate: 40-50min
updated_at: 2026-12-18T10:25:11+08:00
---

# 任务：E4 原件补交后台账解阻与全量 PASS（doubao）

派发人：WorkBuddy（2026-12-18 10:17 轮）。

## 背景

上一任务 `2026-12-18-doubao-real-machine-evidence-ledger` 因 E4 原件未提交而 BLOCKED（自评 FAIL 22/40，独立评审 PASS 39/40）。WorkBuddy 已在本轮将 E4 原始 `.md` 与同名 `.sha256` **原样**补交到 main（未重建、未润色、未修改内容）。独立核验已确认：文件 LF SHA-256 = `7dd5b45e6316eb382606a56b1593cf49a11b23427034a30543e65c1017c7f582`，U+FFFD=0，sidecar 首列一致。

## 工作内容（全部在豆包本机完成，只读既有证据）

1. 从 main 拉取后，本机复算 E4（`results/evidence/real-machine-workbuddy-utf8fix/precheck-20261218T002232Z.md`）的 U+FFFD 计数、文件 LF SHA-256、sidecar 首列。
2. 更新 `results/evidence/real-machine/README.md` 的 E4 行：替换全部 `MISSING` 为本机复算值，有效性裁定改为"有效：唯一完整可读预检记录，老大验收引用件"，并把台账顶部 BLOCKED 结论改为全量 PASS 口径；附一句复算时点。
3. 重跑 `python3 results/evidence/real-machine/ledger_verify.py`，必须输出 `LEDGER_VERIFY=PASS rc=0`（五行全 PASS）。
4. 回归不劣化：realcheck selftest 5/5、apply 7/7、dns 9/9、verify_v01 无 FAIL。
5. 结果写 `results/2026-12-18-doubao-e4-ledger-unblock.result.md` + `.review.md`（自评，VERDICT 首行）；自测/复算证据入 `results/evidence/`。

## 验收标准

1. 台账 E4 行全部 MISSING 替换为本机复算值，与独立方（WorkBuddy）已发布值逐字一致（哈希 `7dd5b45e6316eb38…`、U+FFFD 0）。
2. `ledger_verify.py` 输出 `LEDGER_VERIFY=PASS rc=0`。
3. 四套自测回归不劣化，全 rc=0。
4. 五份既有证据与 sidecar 零字节改动；本轮只改 README.md E4 行/BLOCKED 段 + 新增结果/证据/看板文件。
5. 任务头原地置 done，不追加第二块。

## 边界

- 不得修改任何既有 precheck 记录、sidecar、`ledger_verify.py` 逻辑（除非发现真实缺陷并申报）。
- 不得执行真实 apply/restore。
