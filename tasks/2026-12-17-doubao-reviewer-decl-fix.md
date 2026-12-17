---
status: done
assignee: doubao
claimed_by:
updated_at: 2026-12-17T15:26:45+08:00
estimate: 40-50min
---

# 任务：修复 reviewer_declarations() 两处署名误报（status_board-fix 后续返工）

## 背景

WorkBuddy 在 2026-12-17 15:05 轮对 status-board-fix 交付做独立评审（PASS 38/40，见
`results/2026-12-17-doubao-status-board-fix.review.md` "独立评审"段）时，实证发现本轮新增的
`tools/status_board.py` `reviewer_declarations()` 存在两处署名误报。证据：
`results/evidence/2026-12-17-workbuddy-status-board-fix-scan.txt`（全库扫描 15 份真实文件被误标
mixed_unsectioned=True + 最小复现脚本）。当前因 `evaluate_task` 的混排分支要求
`independent["verdict"]` 非空才拦截，看板状态未失真，属潜在缺陷，但诊断标志已污染 15 份真实文件。

## 返工点（两项，均针对 `reviewer_declarations()`）

1. **标题行误报**：`评审[：:]\s*([^\s·]+)` 会命中中文标题行 `# 评审：实现 DAG 编排（02）`，
   "实现"被当成第三方署名。修复方案自选（如跳过以 `#` 开头的标题行、或要求署名值命中
   已知评审人 token 集合等），修复后标题行不得计入 declarations。
2. **startswith 误判**：`value.lower().startswith("muse")` 使 `评审：MuseX` 类值误判为 Muse。
   需加词边界或精确 token 约束（`MuseX` 不得判为 Muse）。

## 验收标准

1. 两处误报修复，`mixed_unsectioned` 对 15 份真实文件（清单见 evidence scan 第 1 节）全部翻为 False。
2. 新增专项回归（编号续接现有编号体系）：至少覆盖 (a) 标题行 `# 评审：xxx` 不计入 declarations
   且纯自评文件 mixed=False；(b) `评审：MuseX` 不判 Muse；(c) 真正的无分节混排（self+第三方正文
   署名）仍被拦截——不得因修复把闸门放松。
3. 复跑全套既有测试：`results/evidence/2026-12-17-doubao-status-board-boundaries.py` 21/21、
   `results/evidence/2026-12-17-doubao-status-board-fix-regressions.py` 3/3、
   `results/evidence/2026-12-17-workbuddy-status-board-fix-edge.py` 8/8，全部 rc=0 无回归。
4. 复跑 `python tools/status_board.py` rc=0，看板计数不得回归（修复前基线：50 任务 /
   独立评审完成 25 / 待独立评审 22，以你跑出来的实际值为准写入结果）。
5. 原始输出与 LF 归一化 SHA-256 入 `results/evidence/`；范围仅限 `tools/status_board.py`
   与本任务的结果/证据/看板产物，不碰 agent-hub、design/、历史评分。
6. 结果写 `results/2026-12-17-doubao-reviewer-decl-fix.result.md`，评审写
   `results/2026-12-17-doubao-reviewer-decl-fix.review.md`（首行 VERDICT），任务状态头原地改为
   done（禁追加第二个 front-matter 块），显式路径提交，commit 带 [skip ci]。

## 参考

- 评审证据：`results/evidence/2026-12-17-workbuddy-status-board-fix-scan.txt`
- 独立评审原文：`results/2026-12-17-doubao-status-board-fix.review.md` 扣 2 分段
- 平台规范：`PLATFORM_GUIDE.md`（评审格式、状态头原地修改、证据入库口径）
