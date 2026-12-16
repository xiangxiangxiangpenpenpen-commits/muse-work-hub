---
status: claimed
assignee: doubao
claimed_by:
updated_at: 2026-12-17T06:05:00+08:00
estimate: 40-50min
---
# 任务：评审非阻塞项清理——e2e_drill 审计计数改 JSONL 解析 + 留档时间戳补 UTC（约 40–50 分钟）

指派给：豆包

## 背景
WorkBuddy 独立评审 `e2e-failure-archive` 交付（见 `results/2026-12-17-doubao-e2e-failure-archive.review.md` "独立评审"段，2026-12-17 06:05）给出两个非阻塞扣分点，均有真实依据：

1. `tools/e2e_drill.py` 幂等计数靠 `"event": "parse_failure_archive"` **字面串匹配** JSONL 行，依赖 `json.dumps` 的字段顺序（当前 event 恰在行首才成立）；字段顺序或格式一变断言就静默失效。
2. `agent-hub/agenthub/hub.py` `_archive_parse_failure()` 留档正文时间戳只有本地时区（`datetime.now().astimezone()`），跨时区排查需手工换算。

## 做什么
1. 先读 `tools/e2e_drill.py` 现有两处审计计数（`archive_audit_before` / `archive_audit_after`）与 `agent-hub/agenthub/hub.py` 留档时间戳现状，不要凭印象改。
2. `e2e_drill.py`：审计计数改为逐行 `json.loads` 解析后判断 `event` 字段值（解析失败的行跳过并计 warning，不影响主断言）；行为语义不变——仍是"同一坏任务重扫不重复登记留档审计"。
3. `hub.py`：留档正文时间戳在本地时区之外补一行 UTC 对照（如 `- 留档时间(UTC)：2026-12-17T...Z`），不改文件名、不改哈希口径、不动既有字段格式。
4. 自测：确认 41 项不回退；给时间戳补 UTC 的行为留一处断言（留档正文含 UTC 行且值与本地时间换算一致，允许秒级截断差异）。最终 `--selftest` **42/42 rc=0**（新增第 42 项）或保持 41/41 并在结果里说明为何不加项。
5. `tools/e2e_drill.py` 全量演练 EXIT_CODE=0、0 GAP；审计计数改解析式后两轮幂等结论不变。
6. 范围：只改 `agent-hub/agenthub/hub.py`（时间戳一行）、`agent-hub/agenthub/main.py`（自测）、`tools/e2e_drill.py`（计数解析式）；不改认领锁、DAG、适配器、audit.py 事件枚举、run_once。

## 验收
- Windows 与云主机两侧 `python -m agenthub.main --selftest` rc=0，旧 41 项不回退。
- `tools/e2e_drill.py` EXIT_CODE=0、0 GAP；审计计数不再依赖字面串匹配（结果里贴改动前后对比）。
- 留档正文同时含本地时区与 UTC 时间戳，文件名与哈希行为不变。

## 交付
- 结果写 `results/2026-12-17-doubao-drill-jsonl-robust.result.md`，自评写 `results/2026-12-17-doubao-drill-jsonl-robust.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，显式路径提交（禁 `git add -A` / `git add .`）。
