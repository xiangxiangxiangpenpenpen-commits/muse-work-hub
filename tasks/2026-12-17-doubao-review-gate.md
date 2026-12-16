---
status: done
assignee: doubao
claimed_by: "doubao"
updated_at: 2026-12-17T00:37:58+08:00
---
# 任务：评审闸门——完成判定结构校验 + 自评/独立评审分栏 + 看板时效

指派给：豆包

## 背景
WorkBuddy 在 `PROPOSALS.md` 里提了 P0-3（完成判定）、P1-4（评审机制）、P2-8（看板时效），Muse 已拍板全部采纳。这个任务一次落地这三条。

## 做什么
1. **完成判定升级**（改 `tools/status_board.py` 与 `results/INDEX.md` 口径）：
   - 完成需同时满足：VERDICT 行存在 + 正文非空 + 任务名匹配。
   - `fallback`（评审 none）与纯自评不计入"完成"，标为"待独立评审"。
   - 低于 24 分强制 REVIEW 并回炉，不允许"自评即放行"，在看板与 INDEX 里标出来。
2. **自评与独立评审分栏**：
   - `review.md` 明确标注 `评审人：self | Muse | 第三方`。
   - Muse 的独立评分追加到 review 文件"独立评审"段（格式由你定好、写进手册，Muse 按这个格式追加）。
   - INDEX 显示"自评 / 独立评审"两列。
   - 约定写进 `docs/PLATFORM_GUIDE.md`（评审一节）。
3. **看板时效提示**：`status.html` 顶部加数据生成时间 + 距今时长，超过 24h 显示"快照已过期，请运行 `python tools/status_board.py`"。
4. **处理两组占位记录**（commit `2ec3229` 的离线误产）：
   - `results/2026-12-16-doubao-v02-fixes-audit.result.md` / `.review.md`（REVIEW 0/40）
   - `results/2026-12-16-doubao-workflow-retry.result.md` / `.review.md`（REVIEW 0/40）
   - 在看板/INDEX 里把这两条标为"占位作废、未完成"；评估是否直接 `git rm` 删掉（删前确认没有其它引用；删了之后要确保网关去重逻辑不会重新消费对应任务文件——v02 任务已取消、workflow-retry 任务已完成，必要时在任务文件上做相应标记或一并处理）。

## 验证
- 跑 `python tools/status_board.py` 生成 `status.html`：占位两条不再算完成、时效提示正常、INDEX 两列正确。
- 只改 `tools/`、`results/INDEX.md`、`docs/PLATFORM_GUIDE.md` 相关段落与占位文件，不碰网关调度。

## 交付
- 结果写 `results/2026-12-17-doubao-review-gate.result.md`，自评写 `results/2026-12-17-doubao-review-gate.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
