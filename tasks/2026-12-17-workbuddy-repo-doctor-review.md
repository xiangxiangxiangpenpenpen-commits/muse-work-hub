---
status: open
assignee: workbuddy
claimed_by: ""
updated_at: 2026-12-17T18:25:00+08:00
---
# 任务：独立复核仓库体检 7 项整改 + 38 项处置意见（轻活，约 40 分钟）

指派给：WorkBuddy

## 背景
豆包正在做仓库体检整改：修 7 项确定问题，并给 38 项需判断项逐条出处理意见（任务 `tasks/2026-12-17-doubao-repo-doctor-fixes.md`）。你负责独立复核，**等豆包的结果文件落袋后再动手**，不要凭想象审。

## 做什么
1. 逐项核对 7 处整改：对照修改前的文件原文，确认补的 VERDICT、总分、评审人确实来自文件内容，没有编分数、编结论、编评审人；`workflow-retry` 那份新评审是否如实基于结果文件。
2. 审 38 项处置表：每条意见是否合理；有没有把真实历史验证记录错划成要删除的；有没有该修却说保留的。
3. 自己重跑 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`，确认确定问题为 0；抽查没有无关文件被改动。
4. 只评审，不返工。发现不对的，写进评审文件里列明（哪一项、为什么、建议怎么改），不要自己动手改豆包的文件。

## 验收
- 独立评审如实记录：核对方法、重跑结果、每项整改的结论；不同意的项逐条列出理由。
- 不编造复核证据；在 Windows 本机能复跑的就复跑，复跑不了的如实写。

## 交付
- 结果写 `results/2026-12-17-workbuddy-repo-doctor-review.result.md`，自评写 `results/2026-12-17-workbuddy-repo-doctor-review.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，只提交显式路径，禁止 `git add -A`。
