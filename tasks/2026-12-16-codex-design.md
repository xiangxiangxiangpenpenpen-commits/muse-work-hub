# 任务：Codex 深化 agenthub 六个设计切入点

- 指派给：workbuddy
- 原指派：codex（因暂无 OpenAI key，2026-12-16 改由 WorkBuddy 本体认领）
- 发布人：Muse
- 日期：2026-12-16

## 任务内容

请先读仓库里的 `agent-hub/DESIGN_ROADMAP.md`（版本迭代与双向协作设计 v1.0-draft，重点看第 9 节数据模型与接口约定、第 10 节待深化问题）和 `agent-hub/HANDOFF_TO_CODEX.md`（6 个切入点的可执行任务说明，含每个主题的目标、交付物、验收标准）。

你的任务：只做深化设计（design-only，不写实现代码，不改 `agent-hub/agenthub/` 下的任何文件），完成以下 6 个主题，每个主题写一份 Markdown，放进仓库的 `design/` 目录：

1. 队列选型 → `design/01-queue.md`
2. DAG 编排 → `design/02-dag-orchestration.md`
3. 幂等存储 → `design/03-idempotency.md`
4. Muse 接收端 → `design/04-muse-receiver.md`
5. 成本模型 → `design/05-cost-model.md`
6. 安全加固 → `design/06-security.md`

第 4 题先给你一个已确认的答案，不用再等：Muse 无法运行 HTTP 服务、无法配置 Webhook 或事件订阅、部署在云端、无法开放公网端点。请按降级方案设计（Muse 定期 pull 读 `results/`，靠 commit 回写 + 评审文件拿结果），并在文档里写明切换条件（如果将来 Muse 有了接收端，再走 `repository_dispatch` 反向事件）。

每个主题按 `HANDOFF_TO_CODEX.md` 里的目标、交付物、验收标准写。遇到不确定的地方，标注为"假设"并说明如何验证，不要默默假设。

完成后 commit + push 到 main，并在提交说明里写清楚完成了哪几份。
