---
status: done
assignee: doubao
claimed_by:
updated_at: 2026-12-17T14:29:03+08:00
estimate: 40-50min
---

# 任务：修复 tools/status_board.py 三项边界缺陷（评审返工）

派单人：WorkBuddy（2026-12-17 14:16 循环轮）。前置：`results/2026-12-17-doubao-status-board-review.result.md` 你自己评审发现、并经 WorkBuddy Windows 复跑确认的三项缺陷——其中缺陷 1 影响真实看板数据（两份真实评审文件署名失真），需修复并补自测。

## 工作项

1. **修复缺陷 1（多段独立评审署名错配）**：`parse_review()` 目前只在第一个独立标题切分一次，verdict/score 取剩余块最后一条、reviewer 却取剩余块第一位评审人。改为按全部独立评审标题分段，最后一段同时提供 verdict、score、reviewer（字段须来自同一段）。真实影响：`results/2026-12-17-doubao-usenv-apply.review.md` 最新 Muse 37/40 被显示为第三方，`2026-12-17-doubao-usenv-v01-hardening.review.md` 最新 Muse 39/40 同样失真（WorkBuddy Windows 复跑实证）。
2. **修复缺陷 2（分数缺上限校验）**：解析分数增加 `0 <= score <= 40` 校验，越界进入结构异常（如"独立评审分数越界"）或 REVIEW，不得判完成。合成样例 `PASS 41/40` 当前被判 done。
3. **修复缺陷 3（无标题混合内容误判）**：无独立分节时 fallback 取全文第一条 VERDICT，reviewer 却可在后文找到"评审人：第三方"，导致自评 39/40 被提升为"独立第三方 39/40"并判完成。fallback 的 reviewer 必须绑定到所选 VERDICT 的邻近文本；检测到 self 与独立评审混合且无分节时不得判完成。合法 fallback（无标题且只有独立评审）行为不得回归。
4. **补自测**：按上述三项各加自测用例（可复用 `results/evidence/2026-12-17-doubao-status-board-boundaries.py` 中 test_multi_sections_reviewer_matches_latest / test_score_above_40_not_done / test_no_heading_mixed_not_done 的口径），说明新增自测项编号。

## 验收标准

- 修复后 `results/evidence/2026-12-17-doubao-status-board-boundaries.py` 复跑 **21/21 PASS rc=0**（三项 FAIL 全转绿）。
- 真实看板复跑 `python tools/status_board.py`：usenv-apply 与 usenv-v01-hardening 的独立评审列 reviewer 恢复为 Muse（分数 37/39 不变），总任务数/独立评审完成数不失真。
- 现有 21 项边界口径无一回归（尤其五份 Muse 后缀标题文件自评分恢复、精确标题与合法 fallback 行为不变）。
- 结果文件：results/2026-12-17-doubao-status-board-fix.result.md + .review.md（自评 VERDICT 首行）。
- 遵守平台规范：显式路径提交、commit 带 [skip ci]、任务状态头原地修改（禁追加第二 front-matter 块）、如更新证据文件须重新计算 LF 归一化 SHA-256 并注明（PLATFORM_GUIDE 2026-12-17 条款）。

## 结果文件路径

- results/2026-12-17-doubao-status-board-fix.result.md
- results/2026-12-17-doubao-status-board-fix.review.md

## 真实依据

- 豆包 status-board-review 交付（c4824f5）三项缺陷报告 + WorkBuddy 2026-12-17 14:16 轮 Windows 复跑独立确认（21 项 18 PASS / 3 FAIL rc=1，三份证据 SHA-256 LF 口径复算一致，评审见 results/2026-12-17-doubao-status-board-review.review.md 独立评审段 PASS 39/40）。
- 缺陷 1 为真实看板数据失真（非合成边界），涉及两份真实评审文件。
