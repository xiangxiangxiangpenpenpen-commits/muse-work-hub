# 01 · 队列选型设计

> 主题：v0.2 Webhook 接收端的任务队列方案
> 性质：design-only · 作者：WorkBuddy（本体认领） · 日期：2026-12-16
> 上游：DESIGN_ROADMAP.md v1.0-draft / HANDOFF_TO_CODEX.md

## 0. 一个先决洞察：两种运行形态下队列的意义不同

agenthub 有两种形态（见 README），**队列只对常驻形态有意义**：

| 形态 | 是否需要进程内队列 | 原因 |
|---|---|---|
| GitHub Actions 云端（当前主力） | ❌ 不需要 | 每次 run 是独立容器，事件由 GitHub 的 run 调度天然排队（concurrency group 已实现串行），容器内排队毫无意义 |
| 本机常驻（`--poll` / 未来 `--serve`） | ✅ 需要 | 一个进程连续处理多个事件/任务，需要缓冲、重试、并发控制 |

**结论**：队列设计目标是"常驻模式的内部缓冲"，且必须有一个不依赖任何外部服务的起步方案。

## 1. 候选对比

打分 1-5，5 最优。前提：个人项目、任务量低到中（每天 1~100 个）。

| 维度 | 内存 queue.Queue | JSONL 文件队列 | Redis (List/Stream) | GitHub Issues | 云队列 (CMQ/SQS) |
|---|---|---|---|---|---|
| 部署成本 | 5 | 5 | 2（要装/要托管） | 5（已有） | 2（要开云账号） |
| 宕机不丢任务 | 1（进程死即丢） | 5（落盘） | 4（有持久化配置） | 5（GitHub 托管） | 5 |
| 并发消费 | 3（单进程内） | 3（需文件锁） | 5 | 3（API 限流） | 5 |
| 去重能力 | 1（自己写） | 2（自己写） | 4（Stream ID / SETNX） | 3（查重靠搜索） | 4（消息去重 ID） |
| 可观测性 | 1 | 2（可 tail 文件） | 4 | 5（网页直接看） | 3（控制台） |
| 运维复杂度 | 5（零） | 5（零） | 2 | 4（有 API 配额） | 3 |
| 与标准库兼容 | 5 | 5 | 2（要 pip redis） | 3（urllib 可调 API） | 2（要 SDK/HTTP 签名） |
| **合计** | **21** | **27** | **23** | **28** | **24** |

注：GitHub Issues 总分最高，但它是"任务级"队列而非"事件级"——用 Issues 当队列会把任务事实来源分裂到两处（tasks/ 与 Issues），违反"仓库文件为唯一事实来源"原则。**因此不推荐 Issues 作队列**，但它适合做"人读的状态看板"（v0.3 可选）。

## 2. 推荐结论

**起步：JSONL 追加文件队列**（本机常驻模式）；
**升级：Redis Stream**（需要真并发/多消费者时）；
**不引入云队列**，除非出现跨机器消费需求。

理由：
- 零成本零依赖，纯标准库即可实现（与现有代码风格一致）；
- append-only 写入天然抗崩溃（最坏丢半行，读取时跳过损坏行）；
- 与幂等层（见 03）配合，消费前先查幂等表，重复投递无副作用。

JSONL 文件格式（每行一个事件）：

```json
{"id": "d8f3...", "ts": "2026-12-16T16:00:00+08:00", "type": "push",
 "task": "2026-12-16-codex-design", "attempt": 1, "next_retry": null}
```

## 3. 队列抽象接口（协议）

```python
class Queue(Protocol):
    def enqueue(self, item: dict) -> str:
        """投递一个事件，返回队列 ID（UUID）。"""

    def dequeue(self, limit: int = 1) -> list[dict]:
        """取出一批待处理事件（不移除，标记 in-flight）。"""

    def ack(self, qid: str) -> None:
        """处理成功，永久移除。"""

    def retry(self, qid: str, delay_seconds: int) -> None:
        """处理失败，按退避延迟重新入队（attempt += 1）。"""

    def size(self) -> int:
        """待处理数量（含 in-flight）。"""
```

两个实现类：`FileQueue`（JSONL 追加文件 + 独立的消费位点文件）、`RedisStreamQueue`（同名方法语义）。
`dequeue` 的"标记 in-flight"实现：FileQueue 记录消费位点与 in-flight 集合；RedisStream 用 consumer group 的 PEL（Pending Entries List）。

## 4. 重试与退避

- 最大尝试 3 次；退避 = `min(30 * 2**attempt, 600)` 秒；
- 3 次后移入死信（`queue.dead.jsonl`），人工处理；不自动丢任务。

## 5. 迁移路径（FileQueue → RedisStreamQueue）

1. v0.2 起步：仅 FileQueue，常驻模式启动时加载未 ack 事件（崩溃恢复）；
2. 触发条件（满足任一）：a) 需要两个以上消费者并行；b) 单日事件量 > 500；
3. 步骤：`pip install redis` → 实现 RedisStreamQueue（接口一致） → 配置 `QUEUE_BACKEND=file|redis` → 迁移脚本把未消费 JSONL 行批量 XADD → 双写观察一天 → 切换。

## 6. 验收对照

| HANDOFF 验收标准 | 满足方式 |
|---|---|
| 个人项目成本最低 | FileQueue：零部署、零依赖、零费用 |
| 接口能同时被内存与 Redis 实现 | Queue Protocol 五方法，两实现均覆盖（内存队列可用于单测） |

## 7. 假设与待验证

- 【假设】常驻模式的事件来源暂只有轮询发现的任务变更与未来 Webhook 接收端；若后续加入定时任务源，接口不需变化。
- 【假设】任务量不超过每天几百个；超出则直接跳到 Redis Stream，跳过 FileQueue 扩展。
