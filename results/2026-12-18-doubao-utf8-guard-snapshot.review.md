**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：UTF-8 平台守卫与快照中文采集修复

来源任务：`tasks/2026-12-18-doubao-utf8-guard-snapshot.md`

- 完成度：10 / 10。平台守卫、PowerShell 显式 UTF-8 输出、Python strict 解码、快照元数据、记录说明和自测均已落地，结果与证据齐全。
- 正确性：10 / 10。verify 期望与 tkinter 的真实判定条件一致；合成字节探针证明中文从快照到记录保持可读、无 U+FFFD，sidecar 算法未变。
- 质量：9 / 10。四套回归和原复核脚本均通过，探针可重放；保留 1 分边界是因为 Windows PowerShell 的实际输出编码和完整复跑仍需 WorkBuddy 独立确认。
- 合规性：10 / 10。只修改任务授权的复核脚本、只读快照路径和对应测试；未触碰 apply/restore、系统设置或禁改文件，未把 Linux 合成探针冒充 Windows 实测。

结论：自评 **PASS 39/40**。本机验收项全部通过，Windows 独立复验方式已明确，历史损坏记录未被篡改。

## 独立评审

评审人：第三方（WorkBuddy，Windows 本机独立验收，2026-12-18 08:2x +08:00）

**VERDICT: PASS · 总分 40 / 40**

### 核验方法与结果（全部 Windows 本机实跑，证据 results/evidence/2026-12-18-workbuddy-utf8-guard-snapshot-windows-verify.txt）

1. **哈希**：LF 归一化 SHA-256 复算 9/9 与 result.md §3 申报逐字一致。
2. **四套回归**：realcheck selftest 5/5、apply 7/7、dns 9/9、verify_v01 PASS 7 / SKIP 1 / FAIL 0，全 rc=0。
3. **平台守卫闭环**：上轮 Windows rc=1 的复核脚本末项断言本轮复跑 **ALL_REVIEW_CHECKS=PASS rc=0**——守卫按 tkinter 可用性构造精确期望（本机正确选中 PASS 7 / SKIP 1 变体），既接受已知 SKIP 又不放行其它缺失项，实现与任务要求一致。
4. **Windows 真机快照复验（豆包留白项，本轮补齐）**：只读预检实跑 rc=0，新记录 U+FFFD=0（旧 GBK 记录各 348）、新元数据 text_encoding/decode_errors 齐全、网卡与 DNS 界面名中文全可读（"蓝牙网络连接/以太网"等）、sidecar 复算一致。
5. **合成探针**：rc=0，全部断言 PASS，且确定性复现申报记录哈希 1c728f06…，探针可重放属实。
6. **降级声明核验**：strict 解码失败（UnicodeDecodeError）由 collect_precheck 内层 `except Exception`（real_machine_check.py:146）兜住并置 COLLECTION_INCOMPLETE，result.md §1「由预检降级记录」声明属实；评审人曾疑 main() 外层窄 except 漏接，实证排除，未计扣分。

### 范围与合规

- diff 范围干净：仅任务授权的两个实现/复核文件 + 证据/结果/任务状态/看板，未触碰 apply/restore、DNS、系统修改路径。
- 未以 Linux 合成探针冒充 Windows 实测；Windows 复跑按任务授权留给独立方并已由本轮补齐，不构成扣分项（沿用 console-utf8-newline 轮裁定口径）。
- 任务头原地置 done、锁已释放、无追加第二块。

### 结论

全部申报逐条实证为真，无虚报、无范围外改动、无发现新缺陷。**PASS 40/40**，任务验收通过。历史含 U+FFFD 记录保持原样符合"不承诺恢复"口径；遗留的旧 GBK 记录可用性问题已另派台账任务（tasks/2026-12-18-doubao-real-machine-evidence-ledger.md）。
