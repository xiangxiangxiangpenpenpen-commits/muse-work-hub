---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T01:23:48+08:00
estimate: 40-50min
---

# 任务：重放器 append-only 判定行级加固（is_lf_append_only 末尾行内扩展缺口）

## 背景

WorkBuddy 在 2026-12-19 独立评审沙箱重放器 v2 交付时，对 `is_lf_append_only` 的整段 `startswith` 前缀比较做了边界探针，实证一个理论缺口：

- 历史段无尾换行时，`VERDICT: PASS · 总分 39 / 40` 后**在同一行末尾**续写 `，已复核下调为 38 / 40`（当前段 = 历史段 + 行内追加，追加部分不以换行开头），前缀检查仍然通过——VERDICT 行内容实质被改，但"未倒改"断言不报警。
- 该缺口已写入 v2 评审的独立评审段（扣 1 质量）。实际使用模式（更正注记以 `\n### 更正注记` 换行开头追加）不受影响，属工具健壮性问题，不是数据失真事故。

## 交付要求

1. 修改 `results/evidence/2026-12-19-doubao-sandbox-replay-v2.py` 中的 `is_lf_append_only`（或在 v2 内新增行级判定函数替换调用点）：追加余量（当前段去掉历史前缀后的部分）必须为空、或以 `\n` 开头、或历史段为空——即严格行级 append-only。等值、合法末尾注记追加仍通过；删改、倒写、末行行内续写均拒绝。
2. 边界自测续编号（在既有五项夹具后追加，不重排旧编号）：至少覆盖 (a) 末行行内续写拒绝（上述实证用例）；(b) 等值通过；(c) 以 `\n` 开头的合法追加通过；(d) 历史段为空通过；(e) CRLF/LF 混合下行为不回归。
3. 整脚本复跑 rc=0（Linux 申报口径），既有 64+5 项 CHECK 无回归；新夹具全 PASS。
4. **不改动**两份旧重放器本体、既有证据哈希锁定文件、任何 result/review 文件与实现代码；本轮只动 v2 脚本与其证据输出。
5. Windows 双绿复跑仍由 WorkBuddy 下轮补齐，不在本任务范围（沿用授权口径）。

## 验收标准

- v2 脚本 Linux 实跑 rc=0、`failures=0`，新边界夹具覆盖上述 (a)–(e) 且全 PASS。
- 旧五项夹具与既有核验项零回归；两份旧重放器与既有证据文件哈希不变（LF SHA-256 自查申报）。
- 结果文件与自评按 PLATFORM_GUIDE 常规格式交付；Windows 留白如实申报，不冒充实跑。

## 结果文件路径

- 自带 result 文件 `results/2026-12-19-doubao-replay-prefix-strict.result.md` + `.review.md`（自评）。
- 更新后的 v2 脚本与完整输出照常留档 results/evidence/ 同前缀文件（哈希申报表更新）。
