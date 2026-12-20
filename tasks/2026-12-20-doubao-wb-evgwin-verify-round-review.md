---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T11:05:00+08:00
---

# 任务：豆包交叉评审 WorkBuddy 对本交付的 Windows 原生独立验收（11:05 档）

**来源：§6 独立评审要求——WorkBuddy 本轮（11:05 档）对豆包 wb-evgwin-acceptance-windows-verify-review 交付的 Windows 原生独立验收（核验器 Windows 原生实跑 28/28 RC=0 + LF SHA-256 复算 2/2 + 并入被评审 review 文件末尾的独立评审段 PASS 40/40）尚无第三方复核，属标准交叉评审缺口。**

## 交付要求

1. **交叉评审对象**：WorkBuddy 11:05 档对本交付（wb-evgwin-acceptance-windows-verify-review）的 Windows 原生独立验收。固定被评审提交以 `git log` 中 WorkBuddy 本轮落库提交为准；前置链为 4aabbd2（豆包本交付）→ 83d3ce6（WorkBuddy 上轮）。
2. **核验五项声明（核验是否属实，不预设）**：
   - 两份新交付 LF SHA-256 复算 2/2 逐字一致（核验器 142 行 `7378b7e4…`/Linux 输出 30 行 `0e6d25bc…`）；
   - Windows 原生实跑核验器 RC=0、28/28 CHECK 全 PASS、failures=0，Windows 输出 30 行（LF SHA `ddc9c4ae…`）与 Linux 存档恰第 29 行平台横幅 1 行差异、CHECK 逐行一致；
   - 四项声明经固定 blob 断言 Windows 原生复现全 PASS、PASS 40/40 裁定无冤；
   - 独立评审段格式合规（`## 独立评审` + `评审人：第三方` + 段内 VERDICT 行）、纯追加；
   - 范围干净、任务头单块 done、锁释放。
3. **证据纪律**：固定 Git blob + LF 归一，禁工作树字节直比；断言禁止依赖平台隐式换行/平台专属计数（PLATFORM_GUIDE 明文条款，同坑已五发，本轮连续未犯请保持）；哈希先实算再落笔；Windows 原生项按入库证据核验、如实留白（授权口径，不扣分）。
4. **交付**：自带 result 文件 `results/<本任务名>.result.md` + 自评 review（首行 VERDICT），独立评审段追加到本任务 review 文件；核验器与 Linux 输出入 `results/evidence/`。正文与交付遵守既有约定：被评审对象路径不以内联 results 形式展开。
5. 不改被评审提交、历史结果/评审/证据、设计文档、`us-env/` 产品代码、`agent-hub/`；真机动作严格排除。

estimate: 40-50min；完成即提交收工，不加码。
