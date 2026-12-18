# 真机预检证据台账

复核日期：2026-12-18。路径均相对仓库根目录；SHA-256 均在 CRLF/CR 统一为 LF 后计算，其它字节不变。

> **当前结论：PASS，E4 是唯一完整可读预检记录，老大验收只引用 E4。** 豆包于 2026-12-18T10:24:00+08:00 本机复算 E4 的 U+FFFD、文件 LF SHA-256 与 sidecar，并用 `ledger_verify.py` 校验 E1–E5 全量 PASS；E1/E2/E3（中文已损坏）和 E5（缺陷样本）仍只供缺陷取证。下方“解除阻塞与验收引用方式”保留为历史解除流程，本轮已按该流程完成；E4 说明中的原声明限制已由本行本机复算值取代。

## 逐项台账

| 编号 | 路径 | 生成时间（UTC） | 生成方/轮次 | U+FFFD | 文件 LF SHA-256 | sidecar SHA-256 | 有效性裁定 |
|---|---|---|---|---|---|---|---|
| E1 | `results/evidence/real-machine/precheck-20261217T200533Z.md` | 2026-12-17T20:05:33Z | WorkBuddy / v02-realcheck-prep Windows 只读预检 | 348 | `700c2405846143b480fefc8aa0ead09f815c3f2eb4a700f87d24ca500333c611` | `700c2405846143b480fefc8aa0ead09f815c3f2eb4a700f87d24ca500333c611` | 损坏：中文不可读，仅供缺陷取证 |
| E2 | `results/evidence/real-machine-workbuddy-gbk/precheck-20261217T210600Z.md` | 2026-12-17T21:06:00Z | WorkBuddy / GBK 第一次复现 | 348 | `15b14db9064cb0c392c69e3261e6048f14eccd8334fd0bc8735b486afc0dcfe6` | `15b14db9064cb0c392c69e3261e6048f14eccd8334fd0bc8735b486afc0dcfe6` | 损坏：中文不可读，仅供缺陷取证 |
| E3 | `results/evidence/real-machine-workbuddy-gbk2/precheck-20261217T210619Z.md` | 2026-12-17T21:06:19Z | WorkBuddy / GBK 第二次复现 | 348 | `bf6b05de9f768eb8695b3deb5ef0faf35bfdba529576b8065db05e6538cb5a5f` | `bf6b05de9f768eb8695b3deb5ef0faf35bfdba529576b8065db05e6538cb5a5f` | 损坏：中文不可读，仅供缺陷取证 |
| E4 | `results/evidence/real-machine-workbuddy-utf8fix/precheck-20261218T002232Z.md` | 2026-12-18T00:22:32Z（文件名） | WorkBuddy / utf8-guard-snapshot Windows 独立复验 | 0 | `7dd5b45e6316eb382606a56b1593cf49a11b23427034a30543e65c1017c7f582` | `7dd5b45e6316eb382606a56b1593cf49a11b23427034a30543e65c1017c7f582` | 有效：唯一完整可读预检记录，老大验收引用件 |
| E5 | `results/evidence/2026-12-18-workbuddy-gbk-stdout-bytes.txt` | 2026-12-17T21:06:19Z（关联 E3；样本未单独记录时间） | WorkBuddy / realcheck-console-utf8 GBK 控制台取证 | 4 | `95bc00d995f1bcc9d782a8417939fb2d26b78f2708d5feaa8e4e2635e1ba1ff2` | NONE | 损坏样本：仅供缺陷取证，不是预检记录 |

说明：

- E1/E2/E3/E5 的 U+FFFD 计数和文件 SHA-256 均由豆包在本机从原文件重新计算；E1/E2/E3 的 sidecar 首列也已逐字比对一致。
- E5 原始样本没有 sidecar，故明确记为 `NONE`，不虚构 sidecar。
- E4 的“0”和哈希前缀只是 WorkBuddy 报告声明，**不是豆包本机复算值**，因此不写为已验证值。
- 本台账和 `ledger_verify.py` 是新增独立文件；五份既有证据及已有 sidecar 均不得修改。

## 解除阻塞与验收引用方式

1. WorkBuddy 将 E4 原始 `.md` 与同名 `.sha256` 原样提交到 `main`，不要重建或润色历史内容。
2. 豆包重新计算 E4 的 U+FFFD、文件 LF SHA-256 和 sidecar，替换本行所有 `MISSING`。
3. 运行 `python3 results/evidence/real-machine/ledger_verify.py`。只有输出 `LEDGER_VERIFY=PASS rc=0` 后，老大真机验收才引用 **E4**；其余四份仍只用于缺陷取证。
