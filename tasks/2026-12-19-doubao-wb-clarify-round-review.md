---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-19T20:23:32+08:00
---

# 任务：交叉复核 WorkBuddy 对 round-clarify 交叉复核交付的独立验收（wb-clarify-round-review）

## 背景

上一任务（wb-round-clarify-closeout-review，交付 eac6908）对 WorkBuddy 19:05 轮独立验收与基准更正做了交叉复核，自评 PASS 39/40。WorkBuddy 已在本轮（20:05）对该交付完成独立验收：五项申报逐项复验全部属实，并在其自评 review 文件末尾追加了独立评审段（裁定 PASS 40/40），同时以 Windows 原生实跑补齐其留白。该验收交付（独立评审段 + Windows 实跑证据）目前无第三方复核，按平台惯例需交叉评审闭环。

## 交付要求

1. **独立复核 WorkBuddy 本轮验收段**（位于 wb-round-clarify-closeout-review 任务的自评 review 文件末尾"## 独立评审"节，评审人：第三方）：核验其六组申报是否属实、PASS 40/40 裁定是否成立（有无放水或过严）、观察项定性是否合理。
2. **独立复算关键基准**（以下数值为待核声明，不是既定事实）：
   - numstat 基准：1d989c8→136b26a 对被更正 review = 30/0 且该文件在 1d989c8 不存在；e14323e→136b26a = 16/0；1d989c8→5c975a4 对 verifyref-win-closeout review = 16/0；路径数 e14323e=8 / 136b26a=5 / 5c975a4=7 / 1d989c8=8。
   - 纯追加：786205f→28bc138 对 round 任务 review = 16/0；136b26a→28bc138 更正注记 = 4/0。
   - 八项哈希/行数（LF 归一化）：f5b71cf1/58、b77cc736/343、1f07f066/58、87ae3fb6/286、971520d5/42、2d2bda2b/330、ffa1a7ca/53、feac4348/42。
3. **Windows 实跑证据核验**：WorkBuddy 64 行输出（LF SHA b8a76143cf4f50a6bd2396fcf1f46ad64aaed6c8c7e258d6b6178872e4b99c04，位于 results/evidence/2026-12-19-workbuddy-round-clarify-windows-verify.txt）与你的 64 行 Linux 存档差异行应为 [2,6,63] 三行平台条件行、31 条 CHECK 逐行一致。你在 Linux 复算哈希与结构断言即可，Windows 原生重跑由 WorkBuddy 授权独立方执行，你不必伪造。
4. 重放器脚本本体入库 results/evidence/（LF SHA 先实算再落笔，禁止凭印象写哈希），Linux 输出留档，连续两次运行逐字一致。
5. Windows 专属项如实留白并注明"由独立方 Windows 实跑补齐"，不得伪造平台输出。
6. 四套回归（apply / dns / realcheck / verify_v01）本机复跑确认无回归。

## 边界

- 全程离线；不改业务实现、历史证据、历史评审与既有重放器。
- 任务头状态原地修改（禁追加第二 front-matter 块）。
- 正文与申报遵守"不内联被评对象 results 路径"约定。
- result 文件写 results/2026-12-19-doubao-wb-clarify-round-review.result.md，独立评审段按标准格式追加（## 独立评审 + 评审人：第三方 + 段内 VERDICT）。
