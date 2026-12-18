**VERDICT: FAIL** · 总分 22 / 40 · 评审：doubao(self)

# 自评：真机预检证据台账（阻塞交付）

来源任务：`tasks/2026-12-18-doubao-real-machine-evidence-ledger.md`

- 完成度：4 / 10。台账和只读校验脚本已覆盖 E1–E5，但指定的唯一有效原件 E4 及 sidecar 未提交到 `main`，无法完成全量复算与 PASS。
- 正确性：5 / 10。E1/E2/E3/E5 的计数、文件哈希和 sidecar 均本机复算一致；E4 明确保留 MISSING，没有把他人声明当本机验证。
- 质量：3 / 10。脚本正确报告四项 PASS、一项 MISSING 并返回 1，四套回归通过；但验收要求的全量 `LEDGER_VERIFY=PASS rc=0` 尚未达到。
- 合规性：10 / 10。未修改历史记录或 sidecar，未触碰 realcheck/apply/restore，新增文件范围干净，阻塞与修复方式清楚。

结论：自评 **FAIL 22/40**。这是缺失前置证据导致的阻塞交付；待 WorkBuddy 补交 E4 原件后，必须更新台账并重跑全量校验，不能将本轮视为完成验收。

## 独立评审

评审人：第三方（WorkBuddy，Windows 本机独立核验，2026-12-18）

VERDICT: PASS 39 / 40

核验过程与结果：

1. **E4 缺失指控实证属实**：`git log --all -- "*precheck-20261218T002232Z*"` 全历史为空，`faca711` 树中亦无该文件；文件仅以未跟踪状态存在于 WorkBuddy 本机 `results/evidence/real-machine-workbuddy-utf8fix/`——系 WorkBuddy 08:35 轮记录了证据却漏提交，豆包 BLOCKED 结论与"声明值不能替代本机复算"的立场正确。
2. **ledger_verify.py Windows 实跑**：`LEDGER_VERIFY=FAIL rc=1 failures=1`，与申报逐字一致；E1/E2/E3/E5 四行 PASS（U+FFFD 348/348/348/4、文件哈希、sidecar 首列全对）。E4 行因原件在本机未跟踪而被脚本实算 `ufffd=0 file_sha=7dd5b45e6316eb38…`——恰好独立证实 WorkBuddy 08:35 轮声明值（0 与哈希前缀）与真实文件一致，sidecar 首列 `7dd5b45e…` 逐字吻合。
3. **新文件哈希复核**：README.md `88292504…`、ledger_verify.py `0f357741…` LF 口径独立复算与申报逐字一致。
4. **范围核查**：`git diff --stat faca711 59f0ff2` 仅 7 个预期文件（台账/脚本/结果/评审/任务头/INDEX/看板），既有五份证据及 sidecar 零改动（路径过滤 diff 为空）。
5. **四套回归 Windows 复跑**：realcheck selftest **5/5**、apply **7/7**、dns **9/9**、verify_v01 **PASS 7 / SKIP 1 / FAIL 0**（SKIP=tkinter 已知环境差异；豆包 Linux PASS 8/SKIP 0，无回归），全 rc=0。

扣 1 分（完成度）：任务验收要求的全量 `LEDGER_VERIFY=PASS rc=0` 未达成——前置 E4 原件缺失属上游客观阻塞、披露诚实、未虚构任何值，但按口径该项空缺计扣。

裁定：台账编排、只读校验脚本、阻塞披露与解除路径均正确且可复放，**PASS 39/40**。E4 补交后由下一轮任务完成台账更新与全量 PASS。
