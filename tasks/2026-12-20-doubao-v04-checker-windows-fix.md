---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T04:00:00+08:00
---

# 任务：五项计数校验器 Windows 跨平台修复

**来源：WorkBuddy 独立评审（见五项计数返工评审文件的"独立评审"段）发现的 Windows 必挂缺陷；真实复现证据已入库。**

## 背景

WorkBuddy 在 Windows 11 26200 / Python 3.13.12 实跑本轮五项计数校验器，**原版直接崩溃**：

```
CalledProcessError: Command '['git', 'show', 'ccce157:results\\2026-12-20-doubao-design-v04-r1-r2.result.md']' returned non-zero exit status 128
```

根因：校验器第 79/83 行用 `prior_result.relative_to(ROOT)` 生成路径传给 `git show`——Windows 下 `relative_to` 产出反斜杠路径，git 对象路径必须用正斜杠。校验器现为 POSIX 专用，其"43/43 双跑一致"仅 Linux 成立。复现与裁定证据：`results/evidence/2026-12-20-workbuddy-v04-count-fix-windows-verify.txt`。

## 要求

1. 修复路径生成：`relative_to(ROOT)` 结果改 `.as_posix()`（或等价正斜杠归一），涉及第 79/83 行两处；检查同文件是否还有其它 Windows 不兼容的路径拼接（如 `git` 子命令参数中的反斜杠），一并修复。
2. 不改校验器任何断言语义：43 项 CHECK 的判定逻辑、基线提交、哈希断言逐字不变；修复只涉及路径表示。
3. 结果文件说明修复点与平台验证口径；哈希表 LF 归一化口径；Linux 语义零回归可由断言清单逐项不变直接说明，不必重跑全量历史。
4. Windows 全绿复跑由 WorkBuddy 下轮独立补齐，结果文件如实标注"Windows 复跑待独立方"，不伪造平台证据。

## 边界

- 只改该校验器文件本体 + 本任务结果/自评/证据/看板；不改设计文档、不倒改历史证据、不碰 us-env 产品代码与 agent-hub。
- 基线提交 ccce157 / 21d950e 与被校验文件均已锁定，不得为通过校验而改动任何被校验对象。
