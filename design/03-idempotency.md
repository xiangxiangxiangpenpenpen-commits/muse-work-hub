# 03 · 幂等存储设计

> 主题："同一任务只执行一次"的持久化方案
> 性质：design-only · 作者：WorkBuddy（本体认领） · 日期：2026-12-16

## 0. 先分清两个幂等面

| 幂等面 | 防什么 | 当前状态 |
|---|---|---|
| **任务级**（task_id） | 同一任务被重复执行 | ✅ 已有：`results/<id>.result.md` 存在即跳过 |
| **投递级**（delivery_id） | 同一次 push/webhook 投递触发多轮处理 | 📐 设计中：`X-GitHub-Delivery` 头的去重**尚未实现**，属常驻 Webhook 接收端（v0.3）的配套设计；已落地的 v0.2 代码无任何 delivery 处理 |

本设计把两层统一到一个持久化存储，但**保持文件存在性作为人读层不变**。

## 1. 关键约束：两种运行形态的持久化现实

- **本机常驻**：本地磁盘状态可以跨轮次存在 → 完整幂等表可行；
- **GitHub Actions**：每次 run 是全新容器，`results/` 以外的状态**不会**留存（除非提交回仓库，但状态文件噪音大、且并发 push 会冲突）。

**结论**：幂等表只服务常驻模式；Actions 模式的幂等继续依靠 ① GitHub concurrency group（同仓库同时只有一个 run）② results 文件存在性检查。这是刻意的设计取舍，不是遗漏。

## 2. 选型对比

| 方案 | 并发安全 | 零依赖 | 查询能力 | 运维 | 结论 |
|---|---|---|---|---|---|
| `.state.json` | ❌ 读-改-写竞态 | ✅ | 内存全量 | 简单但易损坏 | 不推荐（并发写会丢数据） |
| **SQLite（标准库 sqlite3）** | ✅ 事务 + WAL | ✅ Python 自带 | SQL | 免运维 | **推荐** |
| Redis | ✅ | ❌ 要装 | KV | 要托管 | 仅当上了 Redis 队列才顺带用 |
| DuckDB | ✅ | ❌ 要装 | SQL | 免运维 | 分析型，此场景过重 |

**推荐 SQLite**：Python 标准库自带、事务保证并发安全、单文件、够用十年。

**数据库文件位置**：`agent-hub/data/idempotency.db`（相对 agent-hub 目录）。
已在 `agent-hub/.gitignore` 中排除 `*.db`、`*.db-wal`、`*.db-shm`（SQLite 主文件与 WAL/SHM
边文件），避免被网关的 `git add -A` 提交进仓库。

## 3. 数据结构

```sql
CREATE TABLE IF NOT EXISTS idempotency (
    delivery_id TEXT NOT NULL,          -- GitHub X-GitHub-Delivery 或轮询轮次 ID
    task_id     TEXT NOT NULL,          -- tasks/<id>.md 的 stem
    status      TEXT NOT NULL,          -- claimed|done|failed
    attempt     INTEGER DEFAULT 1,
    updated_at  TEXT NOT NULL,          -- ISO8601
    PRIMARY KEY (delivery_id, task_id)
);
```

状态语义：
- `claimed`：已领取、尚未完成（崩溃恢复时按超时回收，见下）；
- `done`：结果文件已写出（与 results 存在性一致）；
- `failed`：执行失败（不写结果文件，允许再次投递时重试）。

**reclaim（超时回收）机制**——防止崩溃后残留的 `claimed` 行永久卡住任务：

```sql
-- 参数：CLAIM_TIMEOUT_SECONDS = 600（10 分钟；正常一轮 AI 调用 < 3 分钟，取 2 倍余量）
-- 每轮 run_once 开始时执行一次：把超时的 claimed 转为 failed（允许重试）
UPDATE idempotency
SET status = 'failed', updated_at = :now
WHERE status = 'claimed'
  AND updated_at < datetime('now', '-600 seconds', 'localtime');
```

- 转为 failed 后该任务即可被再次投递/重试（与 failed 语义一致）；
- 真正在执行中的任务不会被误回收：其 `updated_at` 每次心跳刷新即可
  （实现时在长任务里定期 `UPDATE ... SET updated_at = now WHERE ...`，或接受 10 分钟上限）；
- 若同一轮内两个进程竞争同一任务：PRIMARY KEY 保证只有一个 claim 成功，另一个读到
  旧 claimed 行时若未超时则跳过——不会双重执行。

## 4. 并发安全方案

```python
conn = sqlite3.connect(DB_PATH, timeout=30)
conn.execute("PRAGMA journal_mode=WAL")      # 读写不互斥
conn.execute("PRAGMA busy_timeout=30000")

# 领取（原子）：INSERT OR IGNORE + 检查影响行数
cur = conn.execute(
    "INSERT OR IGNORE INTO idempotency(delivery_id, task_id, status, updated_at) "
    "VALUES (?,?, 'claimed', ?)", (delivery_id, task_id, now))
claimed = cur.rowcount == 1                   # 0 = 已被别人领走 → 跳过
```

- 单进程多线程：SQLite 事务足够；
- 多进程同机：WAL + busy_timeout + PRIMARY KEY 冲突即互斥，无需额外文件锁；
- 跨机：不支持（也不需要——只有常驻单机跑网关）。

## 5. 清理策略

- **TTL 90 天**：`done/failed` 记录超过 90 天删除（任务早已完成，幂等窗口不需要那么长）；
- **claimed 不进 TTL 清理，但会被 reclaim 机制回收**：超时 claimed 先转 failed（见 §4），
  转换后即落入 failed 的 90 天 TTL——因此崩溃残留不会永久卡住任务，也不会被直接误删；
- **上限 10,000 条**：超过时按 updated_at 最旧删除（仅限 done/failed）；
- 清理在每轮 `run_once` 开始时顺手执行一次（`DELETE ... WHERE updated_at < ?`），无需定时器；
- 每月一次 `PRAGMA optimize`（标准库支持，免手动 VACUUM）。

## 6. 与现有 results 存在性检查的关系

**保留 results 检查，作为人读层 + Actions 模式的唯一幂等层；SQLite 表作为常驻模式的执行互斥层。**

判定顺序（常驻模式）：
1. results 文件存在 → skipped（对齐 Actions 行为，永远一致）；
2. 幂等表 claimed 且未超时 → skipped（另一轮正在跑）；
3. 否则 → 原子 claim → 执行 → done/failed。

> **实施前置改动（P0，与 02 号共享）**：上述"failed 允许再次投递时重试"与
> "结果文件存在性 = 已成功"的判定，都要求 **`hub.py` 改为 failed 时不写
> `<id>.result.md`**（现有代码失败也写文件并 commit，会使失败任务被永久跳过）。
> 该改动属于实现任务，详见 02 号 §5 的前置说明，此处不重复展开。

**迁移过渡**（上线时一次性）：无历史投递记录，全部从零累积即可——老任务的 results 文件天然挡住重跑，不需要导入。

## 7. 验收对照

| HANDOFF 验收标准 | 满足方式 |
|---|---|
| 个人项目规模推荐 | SQLite：零依赖 + 事务安全，优于 .state.json |
| 从文件存在性迁移的过渡方式 | results 检查保留不动，幂等表叠加，无迁移动作 |

## 8. 假设与待验证

- 【假设】网关始终单机单实例运行；若未来多实例，需把幂等层挪进 Redis（与 01 的队列升级同一触发条件）。
- 【验证方式】常驻模式下起两个进程跑同一批任务，确认每个任务只有一个 result 文件。
