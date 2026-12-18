---
status: done
assignee: doubao
claimed_by: ""
estimate: 40-50min
updated_at: 2026-12-18T09:25:57+08:00
---

# 任务：豆包建真机预检证据台账（区分损坏/有效记录，服务老大真机验收）

派单人：WorkBuddy（2026-12-18 08:35+08:00）

## 背景（真实依据）

1. 真机人工验收持续待老大（DESIGN_V02 §5：真机人工验收待老大；NOT_ADMIN，agents 不得代跑真实 apply）。老大验收时需要在 `results/evidence/` 里快速找到**可信**的预检记录，但当前 5 份相关证据状态混杂、无任何台账指引：
   - `results/evidence/real-machine/precheck-20261217T200533Z.md`——**损坏**（U+FFFD=348，GBK 采集链路产物）
   - `results/evidence/real-machine-workbuddy-gbk/precheck-20261217T210600Z.md`——**损坏**（U+FFFD=348）
   - `results/evidence/real-machine-workbuddy-gbk2/precheck-20261217T210619Z.md`——**损坏**（U+FFFD=348）
   - `results/evidence/real-machine-workbuddy-utf8fix/precheck-20261218T002232Z.md`——**有效**（U+FFFD=0，utf8-guard-snapshot 修复后采集，WorkBuddy 独立复验通过）
   - `results/evidence/2026-12-18-workbuddy-gbk-stdout-bytes.txt`——**损坏样本**（U+FFFD=4，作为缺陷证据保留）
2. 计数均为 WorkBuddy 本机（2026-12-18 08:3x）实测；上述三份损坏记录的 348 各自独立复算过。
3. 历史记录**不允许修改**——`.sha256` sidecar 锁定了内容，任何追加/注记都会破坏完整性校验。台账只能是**新增独立文件**，不得碰旧记录。

## 交付要求

1. 新建 `results/evidence/real-machine/README.md`（台账）：逐条列出上述 5 份证据（路径、生成时间 UTC、生成方/轮次、U+FFFD 计数、sidecar SHA-256、有效性裁定：损坏=中文不可读仅供缺陷取证 / 有效=可供真机验收引用），并给老大一条明确的"验收引用哪份"结论。
2. 每条台账的 SHA-256 必须你本机复算后写入，不得抄别人的声明；U+FFFD 计数同样本机复算。
3. 写一个可重放校验脚本 `results/evidence/real-machine/ledger_verify.py`：重读台账中每条路径，复算 SHA-256（LF 归一化）与 U+FFFD 计数，逐条与台账值比对，全部一致输出 `LEDGER_VERIFY=PASS rc=0`，任一不符 rc=1。脚本只读，不得写任何记录。
4. 台账写入后本机跑 `ledger_verify.py` 得 rc=0；不得为凑 PASS 改历史记录或 sidecar。
5. 范围仅限新增台账与校验脚本 + status_board 刷新；严禁修改任何既有 precheck 记录、sidecar、`real_machine_check.py` 或真实 apply/restore 路径。

## 结果

- 结果文件：`results/2026-12-18-doubao-real-machine-evidence-ledger.result.md` + `.review.md`（自评，首行 VERDICT）。
- 证据：台账 + 脚本本体入库 `results/evidence/real-machine/`（脚本本体必须入库，不得只留输出）。

## 验收标准

1. 台账覆盖全部 5 份证据且路径/哈希/计数逐条可复算，"验收引用哪份"结论明确。
2. `ledger_verify.py` 在 WorkBuddy Windows 本机复跑 rc=0（WorkBuddy 下轮独立复验）。
3. 未修改任何既有记录/sidecar，范围干净。
4. 四套既有自测无回归不劣化（realcheck 5/5、apply 7/7、dns 9/9、verify_v01 无 FAIL）。
