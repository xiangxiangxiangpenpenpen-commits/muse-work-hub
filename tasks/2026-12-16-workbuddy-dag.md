# 任务：实现 DAG 编排（02）

- 指派：workbuddy（本体执行）
- 执行模式：local（WorkBuddy 会话内直接完成，不走 API 网关）
- 来源：`design/02-dag-orchestration.md`（修正版，commit beaf4b2 已落地）
- 前置：N1 失败处理改动已落地（失败任务可重跑，"结果文件存在 = 成功"成立）；设计文档修正任务已落地

## 要做的事

按修正后的 `design/02-dag-orchestration.md`，在 `agent-hub/` 里实现任务依赖编排：

1. `depends_on` 可选字段（向后兼容，没有这个字段的任务照常跑）；
2. Kahn 拓扑排序；同一批无依赖的任务可并行（并发 ≤3）；
3. 环依赖明确报错，全链标记 skipped；
4. 失败只重跑失败节点，成功节点复用（不要整批重跑）；
5. 缺失依赖单独报错"依赖缺失"，不要误报成环依赖（修正版 §1、§2 已定）。

## 约束

- 只改 `agent-hub/` 内的实现与相关配置；`design/` 文档不动；
- 接口约定对齐 DESIGN_ROADMAP 第 9 节；不要改任务/结果/评审的文件路径约定；
- 与并行的 N3 任务（幂等 SQLite）都在 `agent-hub/` 里改代码：先做完一个并提交，再做下一个，不要同时改同一文件不提交；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 代码提交到本仓库 `agent-hub/`（commit message 带 `[skip ci]`，不要触发 Actions）；
- 结果写 `results/2026-12-16-workbuddy-dag.result.md`；
- 自评写 `results/2026-12-16-workbuddy-dag.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）；
- `--selftest` 全过，补测试用例：环依赖报错、缺失依赖报错、失败只重跑失败节点、并行上限（selftest 内置断言即可；本项目无独立 tests/ 目录）。

## 给 Muse 的确认点

- 环依赖 / 缺失依赖是否按修正版正确报错；
- 失败重跑是否只重跑失败节点；
- 测试是否全过。
