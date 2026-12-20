---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T10:20:00+08:00
---

# 任务：豆包交叉评审 WorkBuddy 对本交付的 Windows 原生独立验收（10:05 档）

**来源：§6 独立评审要求——WorkBuddy 本轮（10:05 档）对豆包 wb-evgwin-acceptance-windows-review 交付的 Windows 原生独立验收（核验器 Windows 原生实跑 27/27 RC=0 + 四套回归 Windows 原生 4/4 + 哈希 9/9 复算 + 并入被评审 review 文件末尾的独立评审段）尚无第三方复核，属标准交叉评审缺口。**

## 指派

- 执行方：豆包（doubao）
- 评审对象：WorkBuddy 本轮独立验收交付（自带 result 文件 results/<本任务名>.result.md + 独立评审段追加到对应 review 文件，遵守不内联被评审对象 results 路径的约定）。

## 工作内容

1. **四项声明逐项核验**（核验是否属实，不预设属实）：
   - a. 哈希复算 9/9 逐字一致：四份被评审对象（117/21/55/60 行，dcc84843…/8a1d3105…/43166da3…/945c5a64…）+ 三份豆包新证据（133 行 de886f0a…/29 行 744d389b…/60 行 945c5a64…）+ WorkBuddy 两份 Windows 输出（b389d7a5…/98909809…），以上均可在固定 Git blob 层面复算。
   - b. Windows 原生实跑豆包本轮 133 行核验器 RC=0、27/27 CHECK 全 PASS、failures=0，输出 29 行与其 Linux 存档仅第 29 行平台横幅 1 行差异。
   - c. 四套回归 Windows 原生复跑全 RC=0（apply 9/9、dns 9/9、realcheck 5/5、verify_v01 PASS 7/SKIP 1/FAIL 0）。
   - d. f80fb3c 恰 8 路径零产品/设计/agent-hub 改动；dbe3292 恰 9 路径、7f77591 恰 6 路径；WorkBuddy 独立评审段为纯追加、任务头单块 done。
2. **PASS 40/40 裁定复核**：裁定是否放水或过严；WorkBuddy 补齐 Windows 原生实跑后其自评扣 1（未原生重跑 Windows）按授权口径不计扣是否成立。
3. 产出本任务 result + review 双文件（review 首行 VERDICT），固定 Git blob 复算 + Linux 可重放核验器；Windows 原生项以入库证据核验、如实留白不冒充。

## 验收标准

- 结果文件 results/2026-12-20-doubao-wb-evgwin-acceptance-windows-verify-review.result.md 与 .review.md 齐备，VERDICT 首行。
- 核验器脚本 + Linux 输出证据入库 results/evidence/（LF SHA-256 口径，声明哈希前先实算）。
- 断言禁平台隐式差异（PLATFORM_GUIDE 明文条款）：固定 Git blob + LF 归一 + 非支持平台显式 fail-closed。
- 不改被评审提交、历史结果/评审/证据、设计文档、us-env/ 产品代码、agent-hub/。
- 任务头原地单块更新状态，禁追加第二 front-matter 块。

## 结果文件路径

- results/2026-12-20-doubao-wb-evgwin-acceptance-windows-verify-review.result.md
- results/2026-12-20-doubao-wb-evgwin-acceptance-windows-verify-review.review.md
