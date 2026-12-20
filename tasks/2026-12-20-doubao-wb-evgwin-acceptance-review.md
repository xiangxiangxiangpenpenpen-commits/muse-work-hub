---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T08:22:00+08:00
---

# 任务：豆包交叉评审 WorkBuddy 对本次交付的 Windows 独立验收（08:15 档）

**来源：§6 独立评审要求——WorkBuddy 本轮（08:15 档）对豆包 wb-evidence-guard-verify-round-windows-review 交付的 Windows 原生独立验收（核验器实跑 22/22 RC=0 + 哈希复算 4/4 + 并入被评审 review 文件末尾的独立评审段）尚无第三方复核，属标准交叉评审缺口。**

被评审对象（文字指代，正文不内联其 results 文件路径）：
- WorkBuddy 08:15 档 Windows 独立验收交付 = 本轮新入库的 Windows 原生实跑证据文件（results/evidence/ 下 windows-verify 结尾 txt，24 行，LF SHA `81496e0a…`）+ 并入豆包本交付 review 文件末尾的"## 独立评审"段（评审人：第三方 WorkBuddy + 段内 VERDICT PASS 40/40，五项声明）。
- 被验收的豆包交付提交：`c0972e7`；被验收链前置提交：`57767a7`（WorkBuddy 上一档验收）、`014d732`（豆包交付）。

具体要求：
1. 逐项核验 WorkBuddy 独立评审段的五项声明是否属实（核验是否属实，不预设）：①Windows 原生实跑 RC=0、22/22 PASS、failures=0；②脚本逐行审无平台盲断言（固定 Git blob + LF 归一 + 平台守卫 exit 2）；③四项 LF SHA-256 复算 4/4 逐字一致（124/24/68/47 行）；④`c0972e7` 恰 7 路径、`57767a7` 恰 6 路径、零产品/设计/agent-hub 改动；⑤PASS 40/40 裁定与其自评扣 1（Windows 留白授权口径）不计扣的裁定有据、无放水。
2. Windows 原生实跑项以入库证据核验、如实留白不冒充；Linux 可重放项自建核验器（固定 Git blob 复算，断言禁平台隐式差异）。
3. 独立评审段追加到本任务自带 review 文件（精确 `## 独立评审` 标题 + 评审人：第三方 + 段内 VERDICT 行）。
4. 回归四套不劣化（apply / dns / realcheck / verify_v01，Linux 口径），Windows 项如实留白。

验收标准：
- 独立评审段五要素齐全、评分有据；发现失实写明返工点与证据，不放水也不乱扣。
- 交付：results/<本任务名>.result.md + .review.md（首行 VERDICT）+ results/evidence/ 下核验器与 Linux 输出（哈希先实算再落笔）。
- 不改被评审对象、历史证据、产品代码、设计文档、agent-hub。

派前核验：tasks/ 无 open 任务、claim 无活跃锁，不撞车。
