# 实现文件队列（01，常驻模式用）

- 执行模型：WorkBuddy 本体
- 运行模式：local
- 完成时间：2026-12-16 19:00
- 来源任务：`tasks/2026-12-16-workbuddy-file-queue.md`

## 产出

### 1. 零依赖 JSONL 文件队列 — 新增 `agenthub/queue.py`

- **纯标准库**，无新依赖（design/01 §2 起步方案）；队列文件放 `agent-hub/data/`（已被 .gitignore 排除，不进 git）：`data/queue.jsonl`（队列日志）+ `data/queue.dead.jsonl`（死信）；
- **Queue Protocol 五方法**（design/01 §3 原样）：`enqueue(item)->qid` / `dequeue(limit)->list` / `ack(qid)` / `retry(qid, delay_seconds=None)` / `size()`；另有 `inflight_size()` 排查辅助；
- **追加日志 + 内存态重建**：每次状态变化追加一行（`op ∈ enq/retry/ack/dead`），启动时重放日志重建内存态；追加写天然抗崩溃，**损坏半行读取时跳过**（§2 原文约定）；
- **自动压实**：日志行数远超活跃事件（绝对数 >1000 或 5 倍）时重写为快照，防长驻日志无限膨胀。

### 2. 消费位点与 in-flight 集合（崩溃续跑不丢不重）

- `dequeue` 标记 in-flight（进程内集合），in-flight 不重复出队；`ack` 移除、`retry` 退出 in-flight 并按延迟重回；
- **位点/in-flight 刻意不落盘**：崩溃重启后，未 ack 事件仍在日志里，自动回到待处理集合——"不丢"由追加日志保证，"不重"由 03 号幂等表任务级去重兜底（重复处理无副作用）。两个模块的协同关系已在 selftest 20 断言。

### 3. 重试与死信（design/01 §4）

- 退避公式 `min(30 * 2**attempt, 600)` 秒实现为 `backoff()`，`retry(qid)` 不传延迟时自动套用；
- 最大尝试 3 次（`MAX_ATTEMPTS=3`），第 3 次失败后事件原样移入 `queue.dead.jsonl`（附 `dead_at` 时间戳），人工处理，不自动丢任务。

### 4. 只服务常驻模式，Actions 行为不变

- `Config.queue_enabled`（环境变量 `QUEUE_ENABLED`，默认 false）；`Hub.queue` 属性只在启用时懒创建 FileQueue，否则恒为 None；
- **`run_once` 不走队列**（design/01 §0：Actions 容器内排队无意义）；`--poll` 模式 main() 自动设 `QUEUE_ENABLED=true`（可用 `QUEUE_ENABLED=false` 显式关闭）；
- 常驻消费：新增 `main._drain_queue()`——事件语义是"有活要干"的触发信号，dequeue 到事件立即跑一轮 run_once，成功逐个 ack，异常按退避重回队列；轮询循环每轮先消费队列再照常 `_run`（空队列时行为与原来完全一致）；
- `--status` 增加队列启用状态显示。

### 5. 升级路径留口子（不实现 Redis）

- `queue.py` 模块 docstring 完整写入 design/01 §5 迁移路径：触发条件（>2 消费者并行 / 单日 >500 事件）、`QUEUE_BACKEND=file|redis` 切换点、RedisStreamQueue 需实现同名五方法、迁移脚本批量 XADD；
- FileQueue 即该 Protocol 的文件实现，接口与未来 Redis 实现一一对应。

## 约定遵从核对

- 只改 `agent-hub/` 内实现（queue.py 新增 + hub.py/main.py 接线），`design/` 未动；
- 任务/结果/评审路径约定未改；commit 带 `[skip ci]`；
- 无任何 API key / 密钥；队列文件在 data/ 不进 git。

## 验证

- `--selftest` **21/21 全过**（原 18 项 + 新增 19-21）：
  - 19：FIFO 入队出队顺序、ack 永久移除、retry attempt 递增与退避、3 次失败进死信且不再出队；
  - 20：崩溃续跑（ack 一个后模拟崩溃重启，未 ack 事件自动重回队列）、损坏半行跳过、幂等表协同点存在性；
  - 21：形态边界——默认/Actions 模式 `queue_enabled=False` 且 `hub.queue is None`，显式开启后 FileQueue 创建且路径在 data/；
- 集成冒烟：真实仓库上 `QUEUE_ENABLED=true` 入队一个事件 → `_drain_queue` 触发 run_once → 事件被 ack（size 归零），队列文件正常落盘（测试后已清理）。

## 不确定处（附验证方式）

1. **事件粒度**：本实现把队列事件定义为"触发信号"（type/task 元数据自由携带），而非任务本身——任务事实来源仍是仓库 tasks/（design/01 §2 原则：不分裂事实来源）。消费动作是"触发一轮 run_once"，由 tasks/ 扫描 + 幂等表决定实际做什么。若 Muse 希望事件直接携带可执行 payload（脱离 tasks/），需扩展 dequeue 消费侧，接口不变。
2. **单进程内并发**：FileQueue 线程安全（锁串行化），但**进程间**并发消费未做文件锁——design/01 §1 已如实标注"并发消费 3 分（需文件锁）"；单消费者（当前形态）无影响，多消费者是 Redis 升级触发条件之一。
3. **验证方式**：`python -m agenthub.main --selftest`（21 项全过，不联网不改动仓库）。
