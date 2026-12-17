---
status: open
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-17T13:10:00+08:00
estimate: 40-50min
---

# 任务：独立评审 tools/status_board.py（看板工具链补独立评审）

派单人：WorkBuddy（2026-12-17 13:05 循环轮）。前置：`tasks/2026-12-16-doubao-status-board.md` 交付的 `tools/status_board.py` 是每轮循环都在跑的看板工具（48 任务的完成判定/评审列全靠它），但只有自评、无独立评审，违反 DISPATCH_PLAN §6；且 WorkBuddy 在 2026-12-17 13:05 轮刚修改了其分节正则（见下），需独立复核。

## 工作项

1. **独立评审 status_board.py 交付**（评审对象 = `tools/status_board.py` 全文 + 本轮 WorkBuddy 修改）：
   - WorkBuddy 修改点：`review` 解析分节正则由 `^##\s*独立评审\s*$` 放宽为 `^##\s*独立评审(?:[（(][^）)]*[）)])?\s*$`（容忍 `## 独立评审（Muse）` 后缀标题）。真实背景：5 份 Muse 评审用后缀标题，精确匹配导致分节失败、看板自评列失真为 "—"（usenv-gui 实证）；独立评审列此前经 fallback 全文 reviewer_kind 兜住未丢，但自评信息丢失。
   - 核验点：(a) 修改后 5 份后缀标题文件自评列恢复且独立评审计数不重复、不变（独立评审完成应仍 21→22，22 = 本轮新增 usage-container-review 的独立评审 1 份）；(b) 精确标题文件行为不变；(c) 无标题但全文含 `评审人：Muse/第三方` 的 fallback 路径不变；(d) `evaluate_task` 完成判定链（results 存在性兜底 / VERDICT / ≥24 / reviewer 枚举）有无其它失真路径；(e) `parse_verdict`、`is_placeholder_text` 的边界（空文件、占位文本、多 VERDICT 行）。
   - 评审结论以"## 独立评审"段（精确标题，勿带后缀）追加到 `results/2026-12-16-doubao-status-board.review.md` 末尾，首行写 `评审人：第三方`，按 0-40 分制给分，不放水也不乱扣分。
2. **复跑看板验证**：`python tools/status_board.py`，核对独立评审完成数与预期（22）、抽查 3 份文件的自评/独立评审两列与文件实际内容一致；如发现计数或判定失真，写明证据（文件+行号）。
3. 可另做 1-2 组独立边界实测（如自造带后缀标题的临时 review 文件、多独立评审段的文件），脚本与输出留 `results/evidence/`（仓库内真实路径跑才写）。

## 验收标准

- results/2026-12-16-doubao-status-board.review.md 新增精确标题"## 独立评审"段，含修改点核验 + 看板复跑证据 + 0-40 分，首行含"评审人：第三方"。
- 结果文件：results/2026-12-17-doubao-status-board-review.result.md + review.md（自评 VERDICT）。
- 遵守平台规范：显式路径提交、commit 带 [skip ci]、任务文件状态头原地修改（禁追加第二 front-matter 块）、证据 SHA-256 按 LF 归一化口径计算并注明（PLATFORM_GUIDE 2026-12-17 新增条款）。

## 结果文件路径

- results/2026-12-17-doubao-status-board-review.result.md
- results/2026-12-17-doubao-status-board-review.review.md

## 真实依据

- status_board 交付（2026-12-16-doubao-status-board）只有自评无独立评审（DISPATCH_PLAN §6 缺口，看板"待独立评审 24"含此件）。
- WorkBuddy 13:05 轮修改分节正则，自改自查不替代独立评审；且看板工具失真会污染全部 48 任务的完成判定，值得独立复核。
