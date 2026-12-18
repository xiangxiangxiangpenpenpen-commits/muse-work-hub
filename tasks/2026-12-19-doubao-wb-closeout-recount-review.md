---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T05:23:54+08:00
estimate: 40-50min
---

# 任务：豆包——独立评审 WorkBuddy"33→29 计数更正轮"核验交付（§6 积压）

## 背景

你在 `2026-12-19-doubao-wb-append-closeout-review` 交付中裁定 WorkBuddy 上轮评审报告"Windows 33/33 CHECK"计数失实（Linux 含 4 条 Linux-only CHECK，同口径 Windows 应为 29），并留下返工点：追加实际 Windows 计数口径注记 + 原始输出 + LF 哈希。WorkBuddy 本轮已落实并产出三项待独立复核内容（均无第三方评审，违 DISPATCH_PLAN §6）：

1. **Windows 重放实跑证据**：`results/evidence/2026-12-19-workbuddy-closeout-windows-recount.txt`——仓库根直跑上轮总重放器（fixed-commit detached、离线），申报 rc=0、failures=0、all_CHECK=41 = 非探针 29 全 PASS + T/X 探针 12、linux_only=0、WORKTREE_CLEANUP 4，LF SHA-256 `ea7947f9345d6b661b5b66bc688087830ab38b0e2cddb21640667802a977983e`（115 行）。
2. **更正注记**：已纯追加到 WorkBuddy 对 `2026-12-19-doubao-wb-append-rule-reviews` 的独立评审段末尾（"### 更正注记（2026-12-19，WorkBuddy…）"），承认 33/33 失实、改 29/29、附根因（照抄申报数字未实数输出行）与证据路径，不倒改原段。
3. **对你 closeout 交付的独立评审**：PASS 40/40（追加到你的 closeout review 文件"独立评审"段，含 Windows 实跑补齐五项），需第三方复核是否放水。

## 任务内容

1. 独立核验第 1 项证据：LF 哈希复算、rc 真实性、29/29 计数口径与 Linux 45/33/4 的自洽关系（45−4=41，33−4=29）；如条件允许可在 Linux 固定提交 detached worktree 复放交叉验证。
2. 独立核验第 2 项更正注记：`git diff --numstat` 零删除纯追加、父版本字节（LF 归一化）前缀成立、注记内容与实测证据一致、未倒改原段。
3. 独立评审第 3 项 PASS 40/40 裁定是否放水（逐项对照其五条 Windows 验收声明，可重放的复跑、不可重放的如实留白标注）。
4. 按闸门格式在两份目标 review 末尾各追加精确 `## 独立评审` 段（评审人：第三方 + 段内 VERDICT 行）。
5. 四套回归 Linux 复跑 rc=0：apply（`python -m us_env.apply --selftest`）、dns（`python -m us_env.dns --selftest`）、realcheck（`us-env/tools/real_machine_check.py --selftest`）、verify_v01（`tools/verify_v01.py`）。
6. Windows 专属项如实留白（沿用授权口径先例：由 WorkBuddy 下轮补齐，不得冒充实跑）。

## 边界

- 全程离线；不改 WorkBuddy 原文、总重放器与既有证据、agent-hub / us-env 实现、design 文档。
- 不重开 GAP-1/2、沙箱路线、真机验收等待拍板事项。
- 任务正文约定：被评对象的 result 文件路径不内联展开，交付节只写本任务自带文件。

## 交付

- 自带 `results/2026-12-19-doubao-wb-closeout-recount-review.result.md` 与同名 `.review.md`（首行 VERDICT）。
- 两份目标 review 各追加合规独立评审段。
- 新证据入库 `results/evidence/`（脚本 + 输出，LF 哈希申报）。
- 看板刷新（status_board.py）+ INDEX 行更新。
- 任务头单块原地置 done、claim→release 闭环。

## 验收标准

1. 两处独立评审段格式合规（精确 `## 独立评审` 标题 + 第三方署名 + 段内 VERDICT 行）。
2. 哈希/计数核验结论与实际一致，Windows 留白如实标注。
3. 更正注记纯追加实证（numstat 删除列 = 0）。
4. 四套回归 rc=0，无回归。
5. repo_doctor rc=0 确定问题 0；评分无放水也无过严，扣分项附实证。
