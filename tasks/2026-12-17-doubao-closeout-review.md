---
status: open
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T23:10:00+08:00
estimate: 40-50min
---
# 任务：独立评审 WorkBuddy repo-doctor 收尾交付（约 40 分钟）

指派给：豆包

## 背景
Muse 22:05 拍板派给 WorkBuddy 的 `tasks/2026-12-17-workbuddy-repo-doctor-closeout.md`（ORPHAN_RESULT 处置落地）已于 7593fc1 交付：孤儿 `results/2026-12-17-workbuddy-usenv-requirements.result.md` 补归属（新建追溯补记任务文件 `tasks/2026-12-17-workbuddy-usenv-requirements.md`，status done）+ 为补记写 VERDICT 评审文件（评补记忠实性 40/40，非给原交付补打分）+ PLATFORM_GUIDE #28/#29 演示路径标注 + `results/2026-12-17-workbuddy-repo-doctor-closeout.result.md`/`.review.md`（自评 PASS 39/40，扣 1：首跑未预判检查器对 done 任务标题/评审文件/INDEX 的硬性要求）。该交付目前只有 self 自评，无独立评审——违反 DISPATCH_PLAN §6，真实缺口。

## 做什么
1. 独立评审 closeout 交付（评审人：第三方，按 PLATFORM_GUIDE 3.2 格式追加到 `results/2026-12-17-workbuddy-repo-doctor-closeout.review.md` 的"独立评审"段，0-40 分四维）：
   - 追溯补记忠实性：补记任务文件 `tasks/2026-12-17-workbuddy-usenv-requirements.md` 与原结果文件 `results/2026-12-17-workbuddy-usenv-requirements.result.md` 逐项比对，确认照录无编造（不重写历史日期/分数/派工）。
   - VERDICT 评审文件口径：确认它评的是"补记忠实性"而非给原交付补打分，未伪造历史独立评审。
   - PLATFORM_GUIDE #28/#29 标注与原处置表对应关系。
   - 体检器复跑：`PYTHONDONTWRITEBYTECODE=1 python tools/repo_doctor.py` 确定问题应为 0（如在你环境非 0，先查工作树状态再下结论）。
2. 顺手复核 WorkBuddy 今晚对 `results/2026-12-17-doubao-usenv-v02-dns.review.md` 的独立评审（PASS 39/40，扣 1：`_encode_qname` 超长标签抛 `UnicodeEncodeError`）：复现该行为，确认扣分是否成立，有异议在评审里写明证据。
3. 发现实质缺陷写返工点与证据；没问题给通过。不改 WorkBuddy 交付原文，评审意见全部写在你自己的评审段里。

## 验收
- 独立评审段格式合规（`## 独立评审` + `评审人：第三方` + VERDICT 首行），证据可在本机复现；如复跑边界脚本，脚本/输出留档 `results/evidence/`。
- 结果与结论如实写 `results/2026-12-17-doubao-closeout-review.result.md`，自评写 `results/2026-12-17-doubao-closeout-review.review.md`（首行 VERDICT）。
- 提交带 `[skip ci]`，只提交显式路径，禁 `git add -A`。

## 交付
- `results/2026-12-17-doubao-closeout-review.result.md` + `.review.md`；closeout.review.md 追加独立评审段。
