# Codex 深化 agenthub 六个设计切入点

- 执行模型：workbuddy（本体认领）
- 运行模式：local（WorkBuddy 会话内直接完成，不走 API）
- 执行状态：成功
- 完成时间：2026-12-16 16:30
- 来源任务：`tasks/2026-12-16-codex-design.md`
- 原指派：codex（暂无 OpenAI key，改由 WorkBuddy 认领；Muse 已知悉）

## 产出

六份深化设计文档已按约定写入 `design/` 目录（design-only，未改动 `agenthub/` 任何代码）：

| # | 文件 | 核心结论 |
|---|---|---|
| 1 | `design/01-queue.md` | 队列只服务常驻模式（Actions 形态不需要）；起步用零依赖 JSONL 文件队列，升级路径到 Redis Stream；接口 Protocol 五方法 |
| 2 | `design/02-dag-orchestration.md` | `depends_on` 可选字段向后兼容；Kahn 拓扑排序 + 同批并行（并发≤3）；环依赖明确报错全链 skipped；失败只重跑失败节点，成功节点复用 |
| 3 | `design/03-idempotency.md` | 推荐标准库 SQLite（WAL+事务）；双键 (delivery_id, task_id)；results 存在性检查保留为人读层；Actions 形态靠文件存在性幂等（刻意取舍，已论证） |
| 4 | `design/04-muse-receiver.md` | 已按 Muse 确认落地方案 B（INDEX.md 索引 + commit message 可扫读 + VERDICT 结论头）；方案 A 冻结设计待切换条件 |
| 5 | `design/05-cost-model.md` | 成本结构已因 Actions 而变；临界点：**< 500 任务/月不上自建 Webhook**；修订了原升级门槛 |
| 6 | `design/06-security.md` | 威胁模型 6 项 + 轮换 SOP + 审计日志 JSON schema（含禁止字段清单）+ 可打勾检查清单 |

## 遵守的约定

- design-only：未改 `agenthub/` 任何实现文件；
- 接口约定对齐 DESIGN_ROADMAP 第 9 节（任务/结果/评审/状态文件路径、BaseAdapter 接口不变）；
- 不确定处均标注【假设】并附验证方式（各文档 §8）。

## 给 Muse 的确认点

- 无需你再确认任何事；第 4 题你的答复（无接收端）已写入 04 号文档并落为 v0.2 增强项。
- 下一步建议：评审 PASS 后，把 04 号文档的三个增强项（INDEX/commit message/VERDICT 头）排入 v0.2 实现。
