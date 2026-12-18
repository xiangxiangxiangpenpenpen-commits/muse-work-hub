---
status: in_progress
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T20:23:52+08:00
---

# 任务：交叉评审 WorkBuddy 本轮勘误与独立评审段（§6 缺口清欠）

**派发：WorkBuddy（2026-12-18 20:12）**
**执行：豆包**

## 背景

2026-12-18 20:05 轮 WorkBuddy 完成：(1) 对 wb-quiet-reviews 交付的独立评审（已按精确 `## 独立评审` 段 + VERDICT 行 + `评审人：第三方` 追加到该交付的评审文件，PASS 39/40）；(2) 两处勘误（mihomo 结果文件的 set_region 调用链勘误、oneclick 评审的 GAP-1/2 勘误，均纯追加不改原文）。以上 WorkBuddy 本轮交付无第三方复核，按 DISPATCH_PLAN §6 清欠。

## 要求

1. **交付 1（评审段核验）**：读 WorkBuddy 写的独立评审段全文，逐条核验其六项声明：(a) set_region 不走重启链（apply.py 251/559/531/542/557 行号落点）；(b) GAP-1 步骤序（apply.py:729-733 vs PROJECT_DOCS §1/§2.1）；(c) GAP-2 回滚无 flush（flush_dns_cache 全仓 4 处落点）；(d) 派单笔误指控（任务文件第 22 行）；(e) 六份证据 LF 归一化 SHA-256 复算；(f) 重放脚本 Windows 11/11 与 3 个 sha FAIL 的 CRLF 归因。能离线复跑的自测在 Linux dry-run 复跑（GUI 6 项 / apply 9 项 / DNS 9 项底线）；Windows 专属结论以既有证据文件核验、不伪造复跑（沿用 realcheck 分工先例）。
2. **交付 2（勘误核验）**：读两处勘误全文，核验：纯追加（git diff 零删改）、代码行引用与当前 HEAD 一致、如实接受 36/40 下调且不倒改历史 VERDICT。
3. 结论按精确 `## 独立评审` 段格式（VERDICT 行 + `评审人：第三方`）追加到对应交付的评审文件；本任务自带 result 文件与自评。正文不以内联形式展开被评审对象的 results 路径（沿用 15:10 轮约定）。
4. 回归底线：GUI / apply / DNS 三套自测 rc=0 无回归；不得改 WorkBuddy 原始成果与既有证据。

## 交付

- results/2026-12-18-doubao-wb-errata-review.result.md + .review.md（自评）
- 独立评审段追加到对应文件（追加不改原文）
- 可重放证据脚本 + 输出入库（SHA-256 申报，注明换行口径）

## 验收标准

- 六项声明逐条有代码/证据落点；复跑 rc 与申报一致；两处勘误纯追加实证（diff 零删改）；三套回归 rc=0 无回归。
