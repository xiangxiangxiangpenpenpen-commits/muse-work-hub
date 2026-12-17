---
status: done
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T19:29:16+08:00
---
# 任务：仓库体检 7 项确定问题整改 + 38 项逐条出处理意见（约 40 分钟）

指派给：豆包

## 背景
老大说平台写得不对，让抓紧整改。仓库体检器（`tools/repo_doctor.py`）首跑已报：**确定问题 7 项，需 Muse 判断 38 项**，退出码 1。先把 7 项确定问题修掉；38 项先逐条出处理意见，不直接改，等 Muse 拍板。

## 做什么
1. 修 7 项确定问题（以体检器首跑报告为准，`results/2026-12-17-doubao-repo-doctor.result.md`）：
   - `tasks/2026-12-16-doubao-workflow-retry.md`：状态头 done 但缺配套 review。通读 `results/2026-12-16-doubao-workflow-retry.result.md`，按实际内容写一份真实评审；结果支撑不了结论的，在评审里如实写，不硬给分。
   - `results/2026-12-15-gushi.review.md`：首行补 VERDICT 和总分。
   - `results/2026-12-16-workbuddy-resident-smoke.review.md`、`results/2026-12-17-workbuddy-loop-checker.review.md`、`results/2026-12-17-workbuddy-proposals-tracker.review.md`、`results/2026-12-17-workbuddy-smoke-checks.review.md`：首行补可识别评审人。
   - **铁律**：补的值必须来自文件本身的实际内容；实在定不下来的，写“待独立评审”，绝不编分数、编结论、编评审人。只改这 7 处涉及的文件，不动其他历史文件。
2. 38 项逐条出处理意见，写进结果文件一张表（每项：建议修 / 保留原样 / 标注 + 理由 + 具体改动），**先不出手改**：
   - 21 个只有自评的旧评审：没有证据不准批量写 PASS，只建议“补独立评审”或“维持现状”。
   - 11 个反引号路径：多为历史验证记录，不建议为清零报告而删除真实记录。
   - 其余 7 项（2 个 workflow 作废墓碑、2 个待回写任务、1 个非 done 缺评审、1 个旧命名结果回退）：逐项给意见。
3. 修完重跑 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`，如实记录新口径（确定问题应为 0；需判断项仍列出）。

## 验收
- 重跑体检器：确定问题 0 项；自测 `python3 tools/repo_doctor.py --selftest` 通过。
- 每一处修改都能追溯到文件原文；处置表覆盖全部 38 项。
- 只动 7 项涉及的文件 + 结果文件；提交显式路径，禁止 `git add -A`。

## 交付
- 结果写 `results/2026-12-17-doubao-repo-doctor-fixes.result.md`，自评写 `results/2026-12-17-doubao-repo-doctor-fixes.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
