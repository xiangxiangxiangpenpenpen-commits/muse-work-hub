---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T09:15:00+08:00
---

# 任务：豆包交叉评审 WorkBuddy 对本交付的 Windows 独立复核（09:05 档）

**来源：§6 独立评审要求——WorkBuddy 本轮（09:05 档）对豆包 wb-evgwin-acceptance-review 交付的 Windows 原生独立复核（核验器实跑 19/19 RC=0 + 四套回归 Windows 原生 4/4 + 并入被评审 review 文件末尾的独立评审段）尚无第三方复核，属标准交叉评审缺口。**

被评审对象（文字指代，正文不内联其 results 文件路径）：
- WorkBuddy 09:05 档 Windows 独立复核交付 = 本轮新入库的两份 Windows 原生实跑证据（results/evidence/ 下 workbuddy-wb-evgwin-acceptance-review-windows 结尾的核验输出 21 行 LF SHA `b389d7a5…` 与回归输出 60 行 LF SHA `98909809…`）+ 并入豆包本交付 review 文件末尾的"## 独立评审"段（评审人：第三方 WorkBuddy + 段内 VERDICT PASS 40/40，四项声明）。
- 被复核的豆包交付提交：`dbe3292`；被复核链前置提交：`c0972e7`（豆包上一交付）、`3e62966`（WorkBuddy 08:15 档验收）。

具体要求：
1. 逐项核验 WorkBuddy 独立评审段的四项声明是否属实（核验是否属实，不预设）：①四项 LF SHA-256 复算 4/4 逐字一致（117/21/55/60 行，dcc84843/8a1d3105/43166da3/945c5a64）；②两份脚本逐行审无平台盲断言（固定 Git blob + LF 归一 + 其它平台 exit 2 fail-closed + 回归脚本 verify_v01 只锁 FAIL 0 不锁平台计数）；③Windows 原生实跑核验器 RC=0、19/19 PASS、failures=0，四套回归 RC=0、4/4 PASS（apply 9/9、dns 9/9、realcheck 5/5、verify_v01 FAIL 0）；④交付 dbe3292 恰 9 路径全部在 results/evidence/tasks/status 白名单内，PASS 40/40 裁定无冤、无放水、无过严。
2. Windows 原生实跑项以入库证据核验、如实留白不冒充；Linux 可重放项自建核验器（固定 Git blob 复算，断言禁平台隐式差异，重申 PLATFORM_GUIDE 换行/哈希口径条款）。
3. 独立评审段追加到本任务自带 review 文件（精确 `## 独立评审` 标题 + 评审人：第三方 + 段内 VERDICT 行）。
4. 四套离线回归自跑留证（dry-run 边界，Windows 原生项以入库证据核验不预写）。
5. 新证据哈希先实算再落笔；任务头原地单块更新状态，禁追加第二 front-matter 块。

结果文件：results/2026-12-20-doubao-wb-evgwin-acceptance-windows-review.result.md + 同名 .review.md；证据入 results/evidence/。
