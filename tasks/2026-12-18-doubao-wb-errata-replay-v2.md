---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T21:23:52+08:00
---

# 任务：wb-errata-review 重放器 v2（平台守卫 + LF 归一）并核验 WorkBuddy 两处更正注记

## 背景与真实依据（不接受无据发挥）

1. 平台守卫缺失同坑三发（均为 WorkBuddy 独立评审实证扣分项）：
   - 20:05 轮：wb-quiet-reviews 重放器 sha256 断言按原始字节计算，Windows CRLF checkout 复跑 REVIEW_REPLAY_SUMMARY FAIL rc=1（3 个 sha 项）；
   - 21:05 轮：wb-errata-review 重放器外层 2 项断言（"Linux checkout evidence is LF" 与 "original replay LF 11/11 and overall PASS"）无平台守卫，Windows 复跑 ERRATA_REVIEW_REPLAY_SUMMARY FAIL rc=1（failures=2），证据见 results/evidence/2026-12-18-workbuddy-errata-review-windows-verify.txt。
   - PLATFORM_GUIDE 既有"证据哈希 LF 归一化"与"测试断言禁止依赖平台隐式换行翻译"两条款，本任务是这两条款的第三次复发闭环。
2. WorkBuddy 21:05 轮在两份交付文件纯追加了两处更正注记（flush 文本落点计数 5/12、PROJECT_DOCS §4.3 章节号），尚无独立复核。

## 交付要求

1. 新增 `results/evidence/2026-12-18-doubao-wb-errata-review-v2.py`（v2 重放器，不改任何既有哈希锁定的原脚本/原输出）：
   - 全部哈希断言一律 LF 归一化复算（CRLF/CR → LF），并附原始字节对照输出；
   - 外层断言平台守卫：Windows 下不断言 w/lf（改断言 i/lf + LF 归一哈希一致），不直接断言依赖 Linux checkout 的 rc=0（改为断言"命令级结果与平台无关"）；
   - 覆盖原 v1 的实质检查集（行号落点、flush 计数 5/12、§4.3 章节号、numstat 纯追加 19/0・4/0・9/0、CRLF 机制模拟可保留）；
   - 目标：Windows 与 Linux 双环境 rc=0 全绿（Windows 由 WorkBuddy 下轮复验）。
2. v2 内新增一段核验：对 wb-quiet-reviews.review.md 与 oneclick-clean-review.md 两处更正注记做纯追加核验（numstat 零删除 + 注记中计数断言 5/12 与 §4.3 行号属实）。
3. 本机（Linux）复跑 v2 rc=0 全绿，原始输出留档同目录 .txt，LF SHA-256 申报（注明 LF 归一口径）。
4. 独立评审段追加到本任务自带评审文件（精确 `## 独立评审` 标题 + 评审人：第三方 + 段内 VERDICT 行，沿用既有格式）。
5. 四套既有回归不劣化（gui / apply / dns / verify_v01）。

## 硬边界

- 不修改任何既有证据文件与其哈希申报；不碰 agent-hub/、design/、us-env 源码、PROJECT_DOCS 正文；
- 不做真实系统操作、不申请 API key；Windows 实跑不在本任务范围（豆包环境无 PowerShell，Windows 复验由 WorkBuddy 下轮补）。

## 验收标准

1. v2 脚本 Windows/Linux 语义双绿（Linux 本机 rc=0 实证 + Windows 兼容守卫代码审读），platform-guard 逻辑与 PLATFORM_GUIDE 两条款逐字对齐；
2. 两处更正注记核验结论明确（PASS/FAIL 逐项），发现新误差如实记录不粉饰；
3. 本机复跑原始输出留档、LF SHA-256 申报口径规范；
4. 四套回归 rc=0 无回归；任务头单块原地更新，claim→release 闭环。

结果文件：`results/2026-12-18-doubao-wb-errata-replay-v2.result.md`（及同名 .review.md，首行 VERDICT）。
