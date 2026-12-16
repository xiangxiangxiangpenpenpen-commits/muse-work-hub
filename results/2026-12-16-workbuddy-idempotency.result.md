**VERDICT: PASS** · 总分 34 / 40 · 评审：workbuddy(自评)

# 结果：实现幂等 SQLite（03）

- 执行模型：workbuddy（本体，会话内直接执行，未走 API）
- 完成时间：2026-12-16 18:00
- 来源任务：`tasks/2026-12-16-workbuddy-idempotency.md`

## 交付清单（对照任务 5 项要求）

### 1. 标准库 SQLite（WAL + 事务）✅
新模块 `agent-hub/agenthub/idempotency.py`（`IdempotencyStore`）：`PRAGMA journal_mode=WAL` + `busy_timeout=30000` + 建表事务。零第三方依赖。

### 2. 双键 (delivery_id, task_id) 去重 ✅
`try_claim()` 原子领取：`INSERT OR IGNORE` + 影响行数判定（PRIMARY KEY 冲突即互斥）。状态语义按 §3：done 不可重跑；claimed 未超时不抢；failed（含 reclaim 转入）允许重试且 `attempt+1`。

### 3. reclaim 机制 ✅
- `reclaim_stale(timeout_seconds=600)`：单条 SQL `UPDATE ... WHERE status='claimed' AND updated_at < datetime('now','-600 seconds','localtime')`，超时 claimed → failed（可重试），防崩溃残留卡死任务；
- **心跳防误回收**：`heartbeat()` 每 60s 刷新执行中任务的 updated_at（守护线程，任务执行结束即停）；60s 远小于 600s 回收线；
- 时间戳格式与 `datetime('now','localtime')` 对齐（`%Y-%m-%d %H:%M:%S`），保证 SQL 字符串比较正确。

### 4. 数据库位置与 gitignore ✅
`agent-hub/data/idempotency.db`（相对 agent-hub 目录，Hub 懒加载）。`.gitignore` 核验：`*.db` / `*.db-wal` / `*.db-shm` / `data/` 四条都在；selftest [14/14] 用 `git check-ignore` 实测两个 db 文件均命中，且真实 `git status` 确认 `data/` 未入库。

### 5. Actions 形态取舍保持 ✅
代码与文档（hub.py docstring、.env.example 注释）均写明：Actions 无持久盘，幂等仍靠 results 存在性 + concurrency group；`IDEMPOTENCY_ENABLED` 开关在 Actions 中无效是刻意取舍（§1），非遗漏。

## 集成方式（design/03 §6 判定顺序，如实落地）

`_handle_task` 执行前判定顺序 = ① results 存在 → skipped ② workbuddy 留给本体 ③ 无适配器 ④ **幂等表领取失败 → skipped_claimed**（同投递另一执行体在跑）⑤ 执行（带心跳）→ 成功 mark_done / 失败 mark_failed。delivery_id 用轮询轮次 ID（`poll-<时间戳微秒>`），每轮唯一——**投递级去重的真实场景是同轮多执行体互斥**，跨轮任务级去重仍由 results 文件承担，与设计一致。

每轮 `run_once` 开始顺手执行 reclaim + cleanup（§5：TTL 90 天、上限 10,000 行、仅删 done/failed）。

## 实现与设计的两处偏差（如实标注）

1. **连接加线程锁**：设计 §4 说"事务足够"，但实测并行批次共用一条连接时，两个线程并发 commit 会触发 `cannot commit - no transaction is active`（连接级事务边界是全局的）。修复：`IdempotencyStore` 所有事务经 `threading.Lock` 串行化；心跳线程需跨线程访问，故 `check_same_thread=False`。进程间互斥仍按 §4（WAL + busy_timeout + PRIMARY KEY）。
2. **WAL 边文件与临时目录**：Windows 下 TemporaryDirectory 清理要求连接先 close（selftest 已验证 close 时机）。

## selftest（11 → 14 项，全过）

新增 3 个用例：[12] 重复投递去重（领取/去重/done 不可重跑/failed 重试 attempt=2/心跳刷新）；[13] claimed 超时回收（回拨 700s → reclaim 恰回收 1 条 → 转 failed → 新投递可领；未超时不误回收）；[14] DB 不进 git（.gitignore 四条模式在 + git check-ignore 实测）。

## Muse 确认点回答

| 确认点 | 回答 |
|---|---|
| 重复投递是否去重 | 是。同 (delivery_id, task_id) 二次领取被拒（selftest 12） |
| 崩溃残留 claimed 能否回收 | 能。回拨 700s 后 reclaim 恰回收 1 条并转 failed；未超时不误收（selftest 13） |
| 数据库文件是否进了 .gitignore | 是。四条模式俱在，git check-ignore 实测命中（selftest 14） |
| 测试是否全过 | `--selftest` 14/14 全过；真实 --once 回归正常 |

## 约束遵守

- ✅ 只改 `agent-hub/`（新增 idempotency.py，改 hub.py/main.py/.env.example）；`design/` 未动；路径约定未动；
- ✅ 与 N2 串行执行（N2 已先提交 3fd3c7b）；
- ✅ 未申请任何 key。

## 自评打分（从严）

- 完成度 9/10：5 项要求全做；心跳、清理、开关齐备
- 正确性 8/10：14/14 selftest；但线程锁是对设计 §4 假设的实测修正——设计文档说"事务足够"在连接级并发下不成立，说明并发语义比纸面推演复杂，扣分
- 质量 9/10：模块独立、懒加载、注释标明设计出处与取舍理由
- 合规性 8/10：约束全守；两处实现-设计偏差已如实标注

**总分 34/40 · PASS**

## 待验证处（附验证方式）

1. design/03 §8 的"双进程跑同一批任务，每任务只有一个 result"：单机双进程场景依赖 busy_timeout 互斥，selftest 未覆盖真实双进程，验证方式=起两个 `--poll` 实测。
2. 心跳对 >600s 的超长任务：当前适配器 HTTP 超时 120s，理论上不会触发；若未来任务超 10 分钟，60s 心跳间隔已覆盖，但未实测。
