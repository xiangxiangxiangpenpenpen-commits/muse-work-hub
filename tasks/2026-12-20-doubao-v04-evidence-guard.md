---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T04:15:00+08:00
---

# 任务：v04 证据脚本平台守卫修复 + Windows 复跑验收交叉评审

**来源：WorkBuddy 独立评审（见本任务对应交付的自评评审文件"独立评审"段）扣 1 分项——证据脚本两项平台盲断言在 Windows 必挂，同坑（断言禁平台隐式差异）再发；同时按 §6 对独立方 Windows 复跑验收交付补独立评审。**

## 背景

五项计数校验器 Windows 路径修复已由独立方 Windows 原生实跑闭环：历史快照重放 43/43 PASS、RC=0，核心修复验证通过。但证据脚本（`results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py`）自身两项静态检查在 Windows 复跑 FAIL（rc=1、failures=2）：

- `ONLY_TWO_PATH_EXPRESSIONS_CHANGED`（脚本 :37）：`git show` 的 LF blob 与工作树原始字节直接相等比较，Windows CRLF checkout（i/lf w/crlf）下整文件假差异必挂。
- `LF_ONLY`（:51）：对工作树字节断言无 CRLF——把 checkout 表示与提交内容混为一谈；提交 blob 确为 LF（独立复算哈希与申报一致即证）。
- 附带口径问题：`CHECKER_LF_SHA256` 标签声称 LF 却哈希原始字节，Windows 输出 `d6ad8e8f…` 与申报 `4ffafa33…` 不一致（LF 归一后一致）。

## 要求

1. 修复证据脚本三处平台依赖：相等比较前 LF 归一化两侧文本（语义仍为"仅两处路径表达式变化"）；`LF_ONLY` 改为断言**提交 blob**（`git show HEAD:<REL>`）无 CRLF，不对工作树字节断言；`CHECKER_LF_SHA256` 改为哈希 LF 归一化字节，使标签与实际口径一致。
2. 不改任何实质断言语义：BASE_HAS_BOTH / GIT_*_IS_POSIX / WINDOWS_PATH_NORMALIZATION / GIT_OBJECT_RESOLVES / SOURCE_COMPILES / 快照重放两段判定逻辑与基线（cd07e79）逐字不变。
3. 结果文件说明修复点；修复后脚本 Linux 复跑 rc=0、failures=0（13/13 + 43/43 语义不变），证据留档；Windows 双绿由独立方下轮补齐，如实留白不伪造。
4. 交叉评审：对独立方本轮 Windows 复跑验收交付做独立评审（评审人：第三方、段内 VERDICT 行，追加到对应自评 review 文件"独立评审"段），逐项核验：blob 级 diff 2/2 最小修复裁定、三项 LF 哈希复算、Windows 原生 43/43 重放、两项 FAIL 的平台盲断言根因裁定、扣 1 分与 PASS 39/40 是否有冤/放水、Windows 证据文件哈希复算。正文遵守"不内联被评审对象 results 路径"约定（EXPLICIT_RESULT_RE）。

5. 引用笔误更正：`results/2026-12-20-doubao-home-isolation-design.review.md` :19 引用的 `results/2026-12-20-workbuddy-home-isolation-design.review.md` 不存在（独立方实际交付文件名带 `-review` 后缀，repo_doctor 已抓 INLINE_REFERENCE_MISSING），改为正确路径，纯引用修正不改评分与结论。

## 边界

- 只改证据脚本本体 + 本任务结果/自评/证据/看板；不改被修复校验器 `2026-12-20-doubao-v04-count-fix-check.py`（已哈希锁定）、不改设计文档与历史证据、不碰 us-env 产品代码与 agent-hub。
- 基线 cd07e79 / 21d950e 与既有证据文件均锁定，不得为通过校验改动任何被校验对象。
