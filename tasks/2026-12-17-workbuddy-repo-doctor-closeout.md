---
status: open
assignee: workbuddy
claimed_by: ""
updated_at: 2026-12-17T21:50:00+08:00
---
# 任务：收尾——孤儿结果补归属 + 手册演示标注（轻活，约 40 分钟）

指派给：WorkBuddy

## 背景
Muse 已对仓库体检 38 项处置拍板（见 `results/2026-12-17-doubao-repo-doctor-fixes.review.md` 的“独立评审（Muse）”一节），其中两件小事落到你这里做。

## 做什么
1. 给孤儿结果补归属：新建 `tasks/2026-12-17-workbuddy-usenv-requirements.md`（状态 done），如实记录真实历史——这是老大直接交办的活（不是 tasks/ 里的派发任务），交付在 `results/2026-12-17-workbuddy-usenv-requirements.result.md`。只写结果文件里实际有的内容，不编分数、不编日期、不伪造派工；不放宽孤儿规则，不改检查器。
2. 手册演示标注：在 `docs/PLATFORM_GUIDE.md` 示例段，给处置表 #28/#29 的两处演示路径（`tasks/2026-12-16-doubao-demo.md`、`results/2026-12-16-doubao-demo.result.md`）注明“演示路径”，不创建空任务、不创建空结果。
3. 做完重跑 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`，确认确定问题为 0；如实记录复跑结果。

## 验收
- 任务文件内容与结果文件逐项对得上，无编造；手册标注最小化；体检器重跑确定问题 0 项。
- 只动上述两个文件 + 结果文件；提交显式路径，禁止 `git add -A`。

## 交付
- 结果写 `results/2026-12-17-workbuddy-repo-doctor-closeout.result.md`，自评写 `results/2026-12-17-workbuddy-repo-doctor-closeout.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
