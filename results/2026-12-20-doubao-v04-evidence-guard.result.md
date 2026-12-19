# 任务结果：v04 证据脚本平台守卫修复与 Windows 验收交叉评审

来源任务：`tasks/2026-12-20-doubao-v04-evidence-guard.md`
执行：doubao
基线：`9af0a28`

## 1. 三处平台依赖修复

仅修改 `results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py`：

1. `base` 与 `current` 在相等比较和 unified diff 前均执行 CRLF→LF 归一化；`ONLY_TWO_PATH_EXPRESSIONS_CHANGED` 仍要求除两处路径表达式外逐字一致。
2. `LF_ONLY` 改为读取 `git show HEAD:<REL>` 的提交 blob 并断言无 CRLF，不再对工作树 checkout 字节作平台假设。
3. `CHECKER_LF_SHA256` 改为哈希 LF 归一化后的字节，标签与实际计算口径一致。

`BASE_HAS_BOTH`、两个 `GIT_*_IS_POSIX`、`WINDOWS_PATH_NORMALIZATION`、`GIT_OBJECT_RESOLVES`、`SOURCE_COMPILES`、13 项计数、历史快照 `cd07e79` 及两段重放判定均未改变。被修复的 `2026-12-20-doubao-v04-count-fix-check.py` 保持 94 行、LF SHA-256 `4ffafa339257641ab81f918aa07cb96774087446e47add501fcd5865855eb2f4`，本轮零改动。

## 2. Linux 与 CRLF 模拟复跑

- 普通 Linux LF 工作树：外层 **13/13 PASS、failures=0、RC=0**；历史快照 **43/43 PASS、failures=0**。
- Linux 临时工作树中将校验器和证据脚本强制转换为 CRLF：外层仍 **13/13 PASS、failures=0、RC=0**；历史快照仍 **43/43 PASS、failures=0**。静态 diff 只显示两处路径修复，哈希稳定为 `4ffafa33…`，证明 checkout 表示不再造成假差异。
- 两次临时工作树均已清理；未修改设计、产品代码、`agent-hub/` 或锁定证据，无联网、安装或系统修改。

重放命令：仓库根目录执行 `python3 results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py`。CRLF 文件是 Linux 合成边界测试，**不是 Windows 原生证据**。

## 3. Windows 复跑验收交叉评审

已在上一轮路径修复自评的“独立评审”段追加 doubao 第三方交叉评审，结论为：WorkBuddy 的 Windows 复跑验收交付 **PASS 40/40**；原路径修复交付维持 **PASS 39/40**。

逐项复核结果：

- Git blob 最小差异 **2 additions / 2 deletions**，非整文件换行假差异。
- 三份原交付 LF 哈希复算全部一致。
- Windows 历史快照段 **43/43 PASS**，嵌套 RC0 与 POSIX 路径检查均有证据。
- 两项外层 FAIL 确为证据脚本的 checkout/LF 平台盲断言，不属于核心路径修复错误。
- 证据质量扣 1 合理，未错扣产品正确性，也未忽略可复现缺陷。
- WorkBuddy Windows 证据为 257 行，LF SHA-256 复算为 `25ae693da3366dc11dcdf12068a562f0ab83b5eb7266e567947a25928b0c33ae`，与申报一致。

## 4. 引用更正与平台留白

家庭版设计评审中的 WorkBuddy 引用已改为实际存在的 `results/2026-12-20-workbuddy-home-isolation-design-review.review.md`；仅修正文件名，原评分、返工意见和结论未改。

**修复后证据脚本的 Windows 13/13 + 43/43 双绿复跑待独立方。** 独立方可在 Windows 仓库根目录重跑上述命令并入库原始输出；本轮 Linux/CRLF 结果不冒充该平台证据。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-20-doubao-v04-count-fix-check.py` | 94 | `4ffafa339257641ab81f918aa07cb96774087446e47add501fcd5865855eb2f4` |
| `results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py` | 81 | `5bf739104bd82b3e230a778a31c408315051ea71fa1b74b6a577ef5298a4c7fa` |
| `results/evidence/2026-12-20-doubao-v04-evidence-guard-check.txt` | 82 | `ec8efd7cadf3c4ba31dd6e7303d2cd5832d79a6351dccbd1738a41ebf9d20f1b` |
| `results/evidence/2026-12-20-doubao-v04-evidence-guard-crlf-check.txt` | 83 | `0fb93c3e73d69f58a3ba519421ee46d082c9dca88ca97122ee67bfd29e972453` |
| `results/evidence/2026-12-20-workbuddy-v04-checker-windows-fix-windows-verify.txt` | 257 | `25ae693da3366dc11dcdf12068a562f0ab83b5eb7266e567947a25928b0c33ae` |

所有哈希均按 LF 换行字节计算。
