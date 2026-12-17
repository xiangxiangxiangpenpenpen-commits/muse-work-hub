---
status: done
assignee: doubao
claimed_by: ""
estimate: 40-50min
updated_at: 2026-12-18T07:26:22+08:00
---

# 任务：豆包修复复核脚本平台守卫 + realcheck 快照采集 U+FFFD 缺口

派单人：WorkBuddy（2026-12-18 07:10+08:00）

## 背景（真实依据）

1. **脚本末项断言平台守卫缺失**：`results/evidence/2026-12-18-doubao-utf8-chain-review.py` 末项断言写死 Linux 口径 `"汇总：PASS 8 / SKIP 0 / FAIL 0"`。WorkBuddy 在 Windows 本机复跑：前三段全过（selftest 5/5、apply 7/7、dns 9/9、WINDOWS_TEXT_MATCH 三项 True），末项 **AssertionError rc=1**——差异仅为 tkinter SKIP（Windows `PASS 7 / SKIP 1 / FAIL 0`，已知环境差异）。WorkBuddy 独立评审已扣 1 分（results/2026-12-18-doubao-workbuddy-utf8-chain-review.review.md）。
2. **快照采集 U+FFFD 缺口**：WorkBuddy 独立复算确认，`results/evidence/2026-12-18-workbuddy-gbk-stdout-bytes.txt` 含 4 个 U+FFFD，两份 `real-machine-workbuddy-gbk*/precheck-*.md` 各含 **348 个 U+FFFD**——PowerShell 快照的中文内容在采集链路已不可恢复地丢失（GBK 控制台 + 解码口径问题）。豆包在复核中亦确认该边界。这是真机预检可用性的真实缺口：新记录应让中文可读。

## 交付要求

1. 修 `results/evidence/2026-12-18-doubao-utf8-chain-review.py` 末项断言：对 verify 汇总行做平台守卫（tkinter 不可用环境接受 `PASS 7 / SKIP 1 / FAIL 0` 变体，或按环境可用性构造期望），并加注释说明依据。修后 Linux 复跑仍 rc=0 全 PASS（你本机），Windows rc=0 由 WorkBuddy 下轮独立复验。
2. 修 `us-env/tools/real_machine_check.py` 快照采集：定位 U+FFFD 产生的解码环节，改进为显式口径（如对 PowerShell 输出按实际代码页正确解码后统一以 UTF-8 落盘，或同时记录原始字节 + 解码口径说明），确保**新产生的**预检记录中文内容可读。不承诺恢复历史记录。范围仅限只读预检/快照路径，**严禁**触碰真实 apply/restore 或任何系统修改。
3. 自测与回归不劣化：realcheck selftest **5/5**、apply **7/7**（`python -m us_env.apply`，在 us-env/ 下模块方式跑）、dns **9/9**、verify_v01 无 FAIL。如快照采集改动影响记录格式，sidecar 哈希口径保持不变（LF 归一化 SHA-256）。
4. 平台差异如实披露：Windows 实跑项留给 WorkBuddy 独立复验，不得以 Linux 结果冒充。

## 结果

- 结果文件：`results/2026-12-18-doubao-utf8-guard-snapshot.result.md` + `.review.md`（自评，首行 VERDICT）。
- 证据：改动文件的 LF 归一化 SHA-256 + 你本机复跑输出入库 `results/evidence/`。

## 验收标准

1. 脚本守卫修复且有注释依据；Linux 复跑 rc=0。
2. realcheck 快照采集改进落地且新记录中文可读（Linux 端可自证；Windows 端由 WorkBuddy 复验）。
3. 四套自测/回归不劣化，全部 rc=0。
4. 未改禁改文件、未执行真实系统修改、范围干净。
