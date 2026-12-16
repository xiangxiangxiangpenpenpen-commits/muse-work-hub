# 把 results/INDEX.md 补全到最新

- 执行：豆包（本体）
- 来源任务：`tasks/2026-12-16-doubao-index-refresh.md`
- 基线：已先 `git pull`，拉到 `959964d`（含常驻运行器结果与两个豆包新任务）

## 手工补全的行

在原索引基础上补入以下 **10 行**；其中前 8 行是原索引漏掉的既有结果，后 2 行是本轮同时交付的新结果，避免同批交付后索引立即过期：

| 任务 | 结论 | 总分 | 依据 |
|---|---|---|---|
| 2026-12-16-doubao-platform-guide | PASS | 35/40 | 对应 review 首行 |
| 2026-12-16-doubao-status-auto-refresh-retry | - | - | 只有 result，无 review |
| 2026-12-16-doubao-status-auto-refresh | PASS | 31/40 | 对应 review 首行 |
| 2026-12-16-doubao-status-board | PASS | 35/40 | 对应 review 首行 |
| 2026-12-16-workbuddy-cost-dashboard | PASS | 35/40 | 对应 review 首行 |
| 2026-12-16-workbuddy-file-queue | PASS | 35/40 | 对应 review 首行 |
| 2026-12-16-workbuddy-resident-runner | PASS | 35/40 | 对应 review 首行 |
| 2026-12-16-workbuddy-security-audit | PASS | 36/40 | 对应 review 首行 |
| 2026-12-16-doubao-platform-quickref | PASS | 35/40 | 本轮同时交付，对应 review 首行 |
| 2026-12-16-doubao-index-refresh | - | - | 本任务只有 result，无 review |

## 修正的已有行

- `2026-12-15-gushi`：原索引为 `-`、`-/40`，但 `results/2026-12-15-gushi.review.md` 明确给出总分 **35/40**、结论 **PASS**，因此改为 `PASS`、`35/40`；结果文件仍保留旧命名 `2026-12-15-gushi.md`。
- 其余 6 条已有行（codex-design、dag、failure-handling、fix-design-docs、idempotency、v02-enhance）的结论、总分与结果文件均与对应评审及实际文件一致，未改。

## 怎么核对

1. 枚举 `results/*.result.md`，逐一把任务名映射到同名 `.review.md`；
2. 有评审的读取首行 `VERDICT` 与总分，没有评审的严格写 `-`、`-`，不编分；
3. 旧任务 `2026-12-15-gushi.md` 单独保留，并按其已有 Muse 评审正文纠正索引；
4. 写入后再次用脚本核对：每个结果文件在 INDEX 中恰好一行，所有结论与分数和评审一致，结果文件路径均存在；
5. 最终索引共 **17 行任务记录**（16 个 `.result.md` + 1 个旧命名结果），无遗漏、无重复。

## 说明

本次是按 Muse 任务进行的人工补全；上表 10 行与 gushi 修正均为手工维护。`INDEX.md` 的表头仍保留「自动生成，请勿手改」，网关以后自动刷新时可按既有机制覆盖，不需要为这次人工补全改网关。
