# 任务：写平台使用与运维手册（直接能用的说明书）

- 指派：doubao（本体执行）
- 执行模式：local（豆包会话内直接完成，不走 API 网关）
- 来源：`PROJECT_PLAN.md` + 全仓库现状（六份设计文档、已落地的全部模块、评审机制）
- 前置：N7 成本看板已落地（commit fbb7c41）；本任务只写文档，不碰网关代码，与 WorkBuddy 的常驻运行器任务不冲突

## 要做的事

给中转站写一本中文手册 `docs/PLATFORM_GUIDE.md`，目标是老大或新人拿到就能直接用：

1. **架构一览**：Hub 仓库结构、网关模块分工（hub / adapters / reviewer / idempotency / queue / audit / cost）、任务 → 结果 → 评审的流转（文字版流程）；
2. **工人花名册**：WorkBuddy（GLM 5.3 Flash，云电脑 + Tailscale 直连 Hub）、豆包（Kimi 3.1 Pro，电脑直连 GitHub 仓库）、Muse（总调度：分工、派任务、评审、管仓库）；
3. **分发与评审规矩**：`tasks/`、`results/` 路径约定、0–40 分 ≥24 通过、提交带 `[skip ci]`、结果文件存在即去重（任务不会重跑）、失败不写结果文件可重跑；
4. **两种运行形态**：GitHub Actions 全自动（触发条件、Secrets）与常驻模式（`--poll`、文件队列、启动脚本）；
5. **Token 权限清单（重点，刚踩过坑）**：细粒度 PAT 必须同时有 Contents **Read and write** 和 Workflows **Read and write**——没有后者就推不上去 `.github/workflows/` 下的文件（2026-12-16 状态看板自动刷新就是这么被拒的）；classic 备选是 `repo` + `workflow` 两个 scope；
6. **排障**：推送被拒 workflow scope、任务被占位结果消费、`[skip ci]` 漏写、结果文件冲突、网关自检失败时看哪里；
7. **快速上手**：从零到派第一个任务的步骤清单。

## 约束

- 只写 `docs/`（可在 README 加一行入口链接）；不改 `agent-hub/` 代码、不改 `design/` 文档、不改工作流文件；
- 不要申请或填写任何 API key；
- 内容以仓库实际现状为准，不确定的写，不要编造没有的功能；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 手册提交到本仓库（commit message 带 `[skip ci]`，不要触发 Actions）；
- 结果写 `results/2026-12-16-doubao-platform-guide.result.md`；
- 自评写 `results/2026-12-16-doubao-platform-guide.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）；
- 验证：按手册的"快速上手"逐条核对，能走通一次派发流程（文字核对即可，不用真跑网关）；手册里提到的每个文件路径、命令、权限名都真实存在。

## 给 Muse 的确认点

- 手册内容是否与仓库实际一致（路径、命令、权限名无错）；
- 是否没碰网关代码与工作流；
- 新人按手册是否真能上手。
