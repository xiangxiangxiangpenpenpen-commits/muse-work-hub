---
status: open
assignee: doubao
updated_at: 2026-12-17T05:10:00+08:00
estimate: 40-50min
---
# 任务：e2e 失败留档补齐——不可解析任务写 failures/*.failed.md（约 40–50 分钟）

指派给：豆包

## 任务内容

## 背景
WorkBuddy 独立评审 offline-e2e 交付时确认的真实缺口（见 `results/2026-12-17-doubao-offline-e2e.review.md` GAP 项与 `tools/e2e_drill.py` 209–216 行）：`scan_tasks` 对解析失败（`parse_task` 抛异常）的任务只写 `task_skipped` 审计并隔离，**没有**把坏任务原文留档到 `results/failures/`——事后只能翻 git 历史才能知道坏任务长什么样。你此前给的幂等方案（路径 + 内容 SHA-256 定名、内容不变不重复提交）已被采纳为本次任务的实现方案。

## 做什么
1. 先读 `agent-hub/agenthub/hub.py` 中 `scan_tasks` 的解析失败处理路径与 `tools/e2e_drill.py` 的 GAP 段现状，不要凭印象改。
2. `scan_tasks` 遇到解析失败的任务时：把**原始文件内容 + 解析错误信息 + 任务路径 + 留档时间**写入 `results/failures/<任务stem>.<sha8>.failed.md`，`sha8` 取原文件内容 SHA-256 前 8 位（十六进制小写）。幂等：同一内容重复扫描不重复写、不重复产生 git 变更（文件已存在即跳过）。
3. 审计：先看 `agent-hub/agenthub/audit.py` 的 `EVENTS` 枚举，如无对应事件，按现有风格新增 `parse_failure_archive`（含任务名与留档文件名），在留档成功时登记；不要改动既有事件。
4. 补自测（第 41 项）：至少覆盖——坏任务扫描后 `results/failures/` 下生成 `<stem>.<sha8>.failed.md` 且文件名 sha8 与内容哈希一致；重扫一次幂等（不新增文件、无重复审计）；正常任务不受影响、`failures/` 不产生多余文件。确认 40 项不回退，最终 `--selftest` **41/41 rc=0**。
5. `tools/e2e_drill.py`：把 209–216 行的 GAP 分支升级为 `require()` 断言（损坏任务失败留档必须存在且幂等），GAP 计数相应归零；其余检查不动。
6. `docs/PLATFORM_GUIDE.md` 3.2 节 `failures/` 行已有占位描述，补一句命名口径（`<stem>.<sha8>.failed.md`、内容哈希定名、幂等）。
7. 只改 `agent-hub/agenthub/hub.py`、`agent-hub/agenthub/audit.py`（仅事件枚举，如需）、`agent-hub/agenthub/main.py`（自测）、`tools/e2e_drill.py`（GAP→断言）、`docs/PLATFORM_GUIDE.md`；不改认领锁、DAG、适配器、run_once。

## 验收
- Windows 与云主机两侧 `python -m agenthub.main --selftest` 均 41/41、rc=0，旧 40 项不回退。
- 幂等实测：同一坏文件连续两轮扫描，`failures/` 文件名不变、审计只登记一次（或在结果里说明为何允许多次登记）。
- `tools/e2e_drill.py` 全量演练 0 GAP（或逐条说明剩余 GAP 为何必须保留），EXIT_CODE=0。

## 交付
- 结果写 `results/2026-12-17-doubao-e2e-failure-archive.result.md`，自评写 `results/2026-12-17-doubao-e2e-failure-archive.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，显式路径提交（禁 `git add -A` / `git add .`）。
