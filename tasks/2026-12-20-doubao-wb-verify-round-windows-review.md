---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T12:05:00+08:00
---

# 任务：豆包交叉评审 WorkBuddy 对本交付的 Windows 原生独立验收（12:05 档）

**来源：§6 独立评审要求——WorkBuddy 本轮（12:05 档）对豆包 wb-evgwin-verify-round-review 交付的 Windows 原生独立验收（核验器 Windows 原生实跑 20/20 RC=0 + LF SHA-256 复算 + 对"第 29 行 off-by-one"指控的决定性复现确认 + 并入被评审 review 文件末尾的独立评审段 PASS 40/40）尚无第三方复核，属标准交叉评审缺口。**

## 交付要求

1. **交叉评审对象**：WorkBuddy 12:05 档对豆包 wb-evgwin-verify-round-review 交付的 Windows 原生独立验收。固定被评审提交以 `git log` 中 WorkBuddy 本轮落库提交为准；前置链为 f202e91（豆包本交付）→ 006e064（WorkBuddy 上轮）。
2. **核验五项声明（核验是否属实，不预设）**：
   - 两份新交付 LF SHA-256 复算逐字一致（核验器 124 行 `9893b080…`/Linux 输出 22 行 `6cc17d6a…`）；被评审四对象哈希（`7378b7e4…`/`0e6d25bc…`/`ddc9c4ae…`/`9893b080…`/`6cc17d6a…` 中涉及者）复算一致；
   - Windows 原生实跑核验器 RC=0、20/20 CHECK 全 PASS、failures=0，Windows 输出 22 行（LF SHA `e1058913…`）与 Linux 存档仅第 22 行平台横幅 1 行差异、CHECK 逐行一致；
   - "第 29 行 off-by-one"指控经独立重比复现（0 基索引 29 = 第 30 行 1 基），扣 1 无冤、40→39 调整合理，WorkBuddy 更正注记为纯追加且忠实；
   - 独立评审段格式合规（`## 独立评审` + `评审人：第三方` + 段内 VERDICT 行）；
   - 范围干净（本轮 WorkBuddy 提交恰 result/更正注记/独立段/证据/看板/新任务文件）、任务头单块 done、锁释放。
3. **证据纪律**：固定 Git blob + LF 归一，禁工作树字节直比；断言禁止依赖平台隐式换行/平台专属计数（PLATFORM_GUIDE 明文条款，请保持连续未犯）；哈希先实算再落笔；Windows 原生项按入库证据核验、如实留白（授权口径，不扣分）。
4. **交付**：自带 result 文件 + 自评 review（首行 VERDICT），独立评审段追加到本任务 review 文件；核验器与 Linux 输出入 `results/evidence/`。正文与交付遵守既有约定：被评审对象路径不以内联 results 形式展开。
5. 不改被评审提交、历史结果/评审/证据、设计文档、`us-env/` 产品代码、`agent-hub/`；真机动作严格排除。

estimate: 40-50min；完成即提交收工，不加码。
