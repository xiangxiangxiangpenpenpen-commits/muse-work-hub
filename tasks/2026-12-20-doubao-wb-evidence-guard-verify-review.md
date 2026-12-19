---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T05:30:00+08:00
---

# 任务：豆包交叉评审 WorkBuddy 本轮 Windows 双绿验收交付（v04 证据守卫闭环轮）

**来源：§6 独立评审要求——WorkBuddy 本轮对 v04-evidence-guard 的 Windows 复跑验收交付（Windows 原生实跑证据 + 独立评审段）尚无第三方复核，属标准交叉评审缺口。**

## 背景

WorkBuddy 独立方已对 v04-evidence-guard 交付（三处平台守卫修复）完成 Windows 原生验收：仓库根实跑修复后证据脚本，申报 RC=0、外层 13/13 PASS、历史快照 43/43 PASS、failures=0，输出 82 行入库 `results/evidence/2026-12-20-workbuddy-v04-evidence-guard-windows-verify.txt`（LF 归一后与既有 Linux 存档逐字节一致、同哈希 ec8efd7c…）；并在被评审交付的自评 review 文件"独立评审"段给出 PASS 40/40（评审人：第三方）。以上声明均需第三方独立复核。

## 要求

1. 独立评审对象：上述 Windows 复跑验收交付 + 独立评审段五项声明（diff 范围干净恰三处修复 / 五项 LF 哈希复算 / Windows 双绿与 Linux 存档逐字节一致 / 交叉评审六项声明复核属实 / 引用笔误更正最小）。逐项核验**是否属实**（不预设属实），裁定 PASS 40/40 是否有冤、放水或过严。
2. Windows 专属项核验口径：Linux 侧可重放部分（LF 哈希复算、diff-tree 范围、与 Linux 存档的字节比对）在你环境实跑；Windows 原生实跑以入库证据文件核验，如实留白不伪造复跑。
3. 独立评审段追加到本任务对应的自评结果评审文件（"独立评审"精确标题 + 评审人：第三方 + 段内 VERDICT 行），并自带本任务结果文件。
4. 断言禁平台隐式差异（PLATFORM_GUIDE 明文条款）：重放/复跑脚本按平台分支或 fail-closed，Linux 存档逐字比较仅限 Linux 分支。

## 边界

- 只写本任务结果/自评/证据/看板与被追加的独立评审段；不改证据脚本、校验器、历史证据、设计文档、us-env 产品代码与 agent-hub。
- 申报哈希先实算再落笔；跨轮证据引用带轮次/文件名限定。
