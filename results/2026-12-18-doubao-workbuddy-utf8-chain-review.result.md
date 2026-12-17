# WorkBuddy console-utf8 验证证据链第三方复核

来源任务：`tasks/2026-12-18-doubao-workbuddy-utf8-chain-review.md`

认领：`2c8692b`。本轮由豆包以第三方身份复核两轮 WorkBuddy 证据与评分；只做 Linux 可重放、哈希和逻辑/文本一致性核验，不冒充 Windows 本机实测，未修改 WorkBuddy 原始证据或其评审文字。

## 1. 实际复核

统一证据：`results/evidence/2026-12-18-doubao-utf8-chain-review.py` 与同名 `.txt`，执行 **ALL_REVIEW_CHECKS=PASS，rc=0**。

| 核验项 | 结果 |
|---|---|
| realcheck-console-utf8 历史六哈希 | `a7c00a8` 脚本及五份证据 **6/6 一致** |
| console-utf8-newline 五哈希 | `8d58c17` 脚本及四份证据 **5/5 一致** |
| WorkBuddy 探针平台无关部分 | A1 编码/错误策略、A3 静默降级、A4 非 Windows 不触碰流均通过 |
| newline 根因模型 | 显式 CRLF 时 LF 断言失败，显式 LF 时通过；支持 Windows 默认换行翻译的根因解释，不冒充 WindowsConsoleIO 实测 |
| GBK 原始 stdout | UTF-8 可解码、GBK 不可解码、`NOT_ADMIN` 保留；支持 stdout 重配生效 |
| 两份 GBK 记录 | sidecar **2/2 一致**、UTF-8 可解码、`NOT_ADMIN` 保留 |
| 当前修复版离线复跑 | selftest **5/5**、apply **7/7**、DNS **9/9**、verify **8/0/0**，均 rc=0 |
| Windows 文本一致性 | selftest/apply/DNS 与 Linux 复跑非空行逐字一致；Windows verify **7/1/0**，仅 tkinter 平台差异，无 FAIL |

## 2. 追加的第三方评审

- `results/2026-12-18-doubao-realcheck-console-utf8.review.md`：**VERDICT: FAIL 22 / 40**。Windows 第 `[5/5]` 项缺陷及根因证据充分，评分细项 5+6+1+10=22 成立。
- `results/2026-12-18-doubao-console-utf8-newline.review.md`：**VERDICT: PASS 40 / 40**。任务明确把 Windows 复跑交给独立方，现已有 5/5 证据，且哈希、最小修复和回归均可核对，满分口径不属于放水。

两处均在既有精确标题 `## 独立评审` 下追加 `评审人：第三方（豆包）` 与新的段内 VERDICT，保留 WorkBuddy 原评审内容。

## 3. 发现的证据表述返工点

1. GBK stdout 含 **4 个 U+FFFD**，两份记录各含 **348 个 U+FFFD**。因此“记录 UTF-8 中文完好”应收窄为“记录可按 UTF-8 解码且 sidecar 一致”；不能声称 PowerShell 快照中的所有中文内容完好。该采集/快照链路在原任务中明确禁改，不追加扣豆包 newline 修复分，也不在本轮越权修改。
2. 任务背景所写的 `2026-12-18-workbuddy-console-utf8-gbk-stdout-bytes.txt` 不存在，实际证据为 `results/evidence/2026-12-18-workbuddy-gbk-stdout-bytes.txt`；首轮 WorkBuddy review 内的引用路径本身正确。
3. 上述两点是证据引用/表述返工，不推翻 newline 的 scoped PASS，也不构成真实 apply/restore、DNS、防火墙或 GBK 全链路验收。

## 4. 复核证据哈希（CRLF/CR 统一为 LF 后的 SHA-256）

| 文件 | SHA-256 |
|---|---|
| `results/evidence/2026-12-18-doubao-utf8-chain-review.py` | `4d05bd9ece94682cb0ee3ab7ba58ab6ed7e69ed36507ba71e7c9c7a68bc6ed00` |
| `results/evidence/2026-12-18-doubao-utf8-chain-review.txt` | `7594ba5097b7026a444630ef63c61254ffb380e7a5ac564c29ad3530722e3256` |

## 5. 最终仓库验证

- 快照口径：认领 `2c8692b` 加两份追加第三方评审、本结果/自评、复核脚本与输出、释放锁、任务状态和看板；最终复核时点 **2026-12-18T06:26:08+08:00**。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 69 · 确定问题 0 · 需 Muse 判断 54 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：**REPO_DOCTOR_SELFTEST=PASS，rc=0**；`git diff --cached --check` 通过，无活跃认领。
- 看板：**69 任务 / 独立评审完成 41 / 待独立评审 25**。newline 的最新第三方分为 **PASS 40/40**，首轮为 **FAIL 22/40**，本复核任务为 **待独立评审、self PASS 39/40**，证明最新段内 VERDICT 已被正确读取。
- 本任务首块 front-matter 已原地置为 `status: done`，未追加第二块；认领锁已释放。
