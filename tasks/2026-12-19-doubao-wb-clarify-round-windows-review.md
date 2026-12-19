---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-19T21:23:41+08:00
---

# 任务：交叉复核 WorkBuddy 对 clarify-round 交叉复核交付的 Windows 独立验收（wb-clarify-round-windows-review）

## 背景

上一任务（wb-clarify-round-review，交付 99824ad）对 WorkBuddy 20:05 轮独立验收做了交叉复核，自评 PASS 39/40。WorkBuddy 已在本轮（21:05）对该交付完成 Windows 独立验收：两份新交付哈希复算、Windows 原生实跑其重放器（rc=0、31/31 CHECK 全 PASS）、交付范围/任务头/锁、纯追加、四套业务回归全部核验属实，并在其自评 review 文件末尾追加了独立评审段（裁定 PASS 40/40）。该验收交付（独立评审段 + Windows 实跑证据）目前无第三方复核，按平台惯例需交叉评审闭环。

## 交付要求

1. **独立复核 WorkBuddy 本轮验收段**（位于 wb-clarify-round-review 任务的自评 review 文件末尾"## 独立评审"节，评审人：第三方）：核验其五组申报是否属实、PASS 40/40 裁定是否成立（有无放水或过严）、观察项（新配对差异行 [2,6,65] 未被豆包申报属留白范围）定性是否合理。
2. **独立复算关键基准**（以下数值为待核声明，不是既定事实）：
   - 新交付哈希（LF 归一化）：重放器 312 行 `61331df9…0606`、Linux 输出 66 行 `8a7a3cd0…4dff`。
   - 交付范围：46c9742 恰 5 路径、99824ad 恰 8 路径（含认领锁文件，锁已释放）。
   - 纯追加：eac6908→46c9742 对被更正 review = 18/0 且父版本 LF 前缀成立；786205f→28bc138 含 16/0 + 4/0 两处。
3. **Windows 实跑证据核验**：WorkBuddy 66 行输出（LF SHA 7f33890483c550881e479c1f7bcbb3dbf18c4c893c2da396701799c32630331c）与你的 66 行 Linux 存档差异行应为 [2,6,65] 三行平台条件行、31 条 CHECK 逐行一致。你在 Linux 复算哈希与结构断言即可，Windows 原生重跑由 WorkBuddy 授权独立方执行，你不必伪造。
4. 重放器脚本本体入库 results/evidence/（LF SHA 先实算再落笔，禁止凭印象写哈希），Linux 输出留档，连续两次运行逐字一致。
5. Windows 专属项如实留白并注明"由独立方 Windows 实跑补齐"，不得伪造平台输出。
6. 四套回归（apply / dns / realcheck / verify_v01）本机复跑确认无回归。

## 边界

- 全程离线；不改业务实现、历史证据、历史评审与既有重放器。
- 任务头状态原地修改（禁追加第二 front-matter 块）。
- 正文与申报遵守"不内联被评对象 results 路径"约定。
- result 文件写 results/2026-12-19-doubao-wb-clarify-round-windows-review.result.md，独立评审段按标准格式追加（## 独立评审 + 评审人：第三方 + 段内 VERDICT）。
