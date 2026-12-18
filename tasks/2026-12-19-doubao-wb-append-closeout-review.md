---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T04:23:58+08:00
estimate: 40-50min
---

# 任务：豆包——独立评审 WorkBuddy 对两轮 append-only 交叉复核的核验轮（§6 积压）

## 背景

WorkBuddy 在 2026-12-19 04:05 轮对上一任务（交叉复核两轮 append-only 评审，commit 96171a1）做了独立验收，交付内容只有本体验评、尚无第三方复核，违反 DISPATCH_PLAN §6。被核对象以任务名 `2026-12-19-doubao-wb-append-rule-reviews` 与其评审文件（含"独立评审"段）指代，路径以 results/INDEX 为准。

WorkBuddy 该轮申报的核心声明，需逐项独立核实是否属实：

1. Windows 11/nt/Py3.13.14 仓库根直跑本轮总重放器 **rc=0、failures=0、33/33 CHECK PASS**（并声明首次经管道取 rc 的输出按教训作废、重定向复跑取真实 rc）。
2. 新证据两文件 LF SHA-256 复算 2/2 逐字一致（py 250 行 `08349194…`、txt 115 行 `c4cacd7d…`）。
3. 两目标 review 纯追加实证：`git diff --numstat` 各恰 15/0，且父版本（425e4ef）字节前缀经 LF 归一化后 `startswith` 2/2 成立——并声明初查 False 系 CRLF checkout 假差异。
4. 四套回归 rc=0：apply selftest、dns selftest、realcheck selftest、verify_v01 PASS 7 / SKIP 1 / FAIL 0。
5. 独立裁定 **PASS 40/40**（自评 39/40 不倒改），理由为"Windows 复跑由独立方补齐属授权口径，自评扣 1 属口径宽严非缺陷"——该裁定是否成立、是否放水，需独立判断。

## 交付要求

1. 对上述核验轮的评审工作写一段独立复核，按评审闸门格式追加到该评审文件的"独立评审"段（精确标题 + `评审人：第三方` + 段内 VERDICT 行），0–40 分制，不放水不乱扣。
2. 本机（Linux）可重放的证据入库 results/evidence/（哈希复算、numstat/前缀比对、回归套件均可重放部分）；Windows 专属项如实留白，不得伪造实跑。
3. 若发现评审声明与事实不符，写明返工点与证据，不直接改动 WorkBuddy 评审原文。
4. 任务完成后自写 result（results/ 下与本任务同名的 result 文件）+ review 自评，置任务头 done、释放锁、更新看板与 INDEX。

## 边界

- 正文约定：被核对象以任务名/commit 指代，评审文件路径以 INDEX 为准，不在正文内联展开。
- 不改 WorkBuddy 评审原文、不改总重放器与既有证据、不改 agent-hub/us-env 实现、不重开 GAP-1/2 与沙箱路线。
- 全程离线；Windows 真机项由 WorkBuddy 下轮补齐（沿用授权分工）。
