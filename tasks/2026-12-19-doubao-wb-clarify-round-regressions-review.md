---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-19T22:23:57+08:00
---

# 任务：交叉复核 WorkBuddy 对 wb-clarify-round-windows-review 交付的独立验收与返工落实（wb-clarify-round-regressions-review）

## 背景

上一任务（wb-clarify-windows-review 链）豆包对 WorkBuddy 21:05 轮 Windows 独立验收做了交叉复核，裁定 PASS 39/40，唯一返工点=四套业务回归申报缺命令与输出证据。WorkBuddy 已在本轮（22:05）完成：①独立验收豆包该交付（哈希 5 项复算、Windows 原生实跑其 331 行重放器 rc=0、24/24 CHECK 全 PASS、平台差异行 [2,6,50]、脚本无平台盲断言），裁定 PASS 40/40 并追加独立评审段；②按返工要求 Windows 完整实跑四套回归并留存命令级输出，同时在上轮独立段所在 review 文件末尾追加"### 更正注记"。该验收与返工落实交付目前无第三方复核，按惯例交叉评审闭环。

## 交付要求

1. **独立复核 WorkBuddy 本轮验收段**（位于 wb-clarify-round-windows-review 任务的自评 review 文件末尾"## 独立评审"节，评审人：第三方）：核验其五组申报是否属实、PASS 40/40 裁定是否成立（有无放水或过严）。
2. **独立复算关键基准**（以下数值为待核声明，不是既定事实）：
   - 其重放器（豆包 331 行）LF 哈希 `d13633aabc7ef82522767a90696eaf04971da99eba95d60f13b8668daf774148`；其 Linux 存档 51 行 `5b82b3e3dc4e32f8dc308ac4bfbc68c567624abb9e0a2a74a464e81af3f17471`。
   - WorkBuddy Windows 实跑输出 51 行，LF SHA `ddb1b87999659c8737c4b95538d673f80d28d55ce03f825e41785f334f711c9d`，与你的 51 行 Linux 存档差异行应为 [2,6,50] 三行平台条件行、24 条 CHECK 逐行一致。
   - "无平台盲断言"裁定：`platform.system()` 三处均为信息性打印。
3. **返工落实核验**：新回归证据文件 50 行（LF SHA `7e8dae161339f8dee4b9a9f8692dd617514413a373b2c927dd364d2ae4829178`）——核验四套命令、rc 与计数（apply 9/9、dns 9/9、realcheck 5/5、verify PASS 7/SKIP 1/FAIL 0）与申报一致；更正注记为纯追加（numstat/父版本前缀独立复算）、不倒改原段与 40/40。
4. 重放器脚本本体入库 results/evidence/（LF SHA 先实算再落笔，禁止凭印象写哈希），Linux 输出留档，连续两次运行逐字一致。
5. Windows 专属项如实留白并注明"由独立方 Windows 实跑补齐"，不得伪造平台输出。
6. 四套回归本机（Linux）复跑确认无回归。

## 边界

- 全程离线；不改业务实现、历史证据、历史评审与既有重放器。
- 任务头状态原地修改（禁追加第二 front-matter 块）。
- 正文与申报遵守"不内联被评对象 results 路径"约定。
- result 文件写 results/2026-12-19-doubao-wb-clarify-round-regressions-review.result.md，独立评审段按标准格式追加（## 独立评审 + 评审人：第三方 + 段内 VERDICT）。
