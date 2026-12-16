# 任务：状态看板自动刷新（Actions 工作流）

- 指派：doubao（本体执行）
- 执行模式：local（豆包会话内直接完成，不走 API 网关）
- 来源：上一个任务刚做的状态看板（`tools/status_board.py` + `status.html`，commit 9d4226d）
- 前置：N7 成本看板正在由 WorkBuddy 实现中（改 `agent-hub/` 代码，本任务不碰网关代码，两边不冲突）

## 要做的事

让状态看板不用手动重跑脚本，每次仓库有新进展就自己刷新：

1. **新增工作流** `.github/workflows/status-board.yml`：推 main 后自动跑 `python3 tools/status_board.py`，`status.html` 有变化就提交回 main；
2. **触发范围**：只监听看板输入相关的路径（`tasks/**`、`results/**`、`tools/**`、`agent-hub/**`、`PROJECT_PLAN.md`），其它改动不触发；
3. **防循环**：工作流自己的提交 message 必须带 `[skip ci]`，且只提交 `status.html` 一个文件，不提交其它东西；确保它不会自己触发自己、也不会触发网关的 agenthub 工作流（网关只监听 `tasks/**`、`agent-hub/**`，且 `[skip ci]` 的提交不触发 Actions）；
4. **最小依赖**：只用 `actions/checkout`，直接用 runner 自带的 python3，不引 setup-python 之外的外部 Action；不用任何 secret 和 key；
5. **可观测**：结果文件里写明怎么在 GitHub Actions 页面看它跑没跑、成功没有。

## 约束

- 不改 `agent-hub/` 网关代码，不改 `design/` 文档，不改 `tools/status_board.py` 的输入口径（有 bug 可以修，修了要在结果文件里写明）；
- 不要申请或填写任何 API key；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 工作流文件提交到本仓库（commit message 带 `[skip ci]`，不要触发网关工作流）；
- 结果写 `results/2026-12-16-doubao-status-auto-refresh.result.md`；
- 自评写 `results/2026-12-16-doubao-status-auto-refresh.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）；
- 验证：工作流文件 YAML 语法正确；推上去后在 Actions 里能看到它跑了一次且 `status.html` 被正常更新（或写明为什么本次没触发、如何手动触发验证）。

## 给 Muse 的确认点

- 工作流是否只在输入路径变化时触发；
- 自己的提交是否带 `[skip ci]` 且只含 `status.html`；
- 是否没碰网关代码。
