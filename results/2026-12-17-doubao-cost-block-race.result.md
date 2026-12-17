# 结果：block 模式阈值判定与记账原子化

## 实现

1. `CostTracker` 新增进程内 API 额度预占：`reserve_api()` 在同一把 `_lock` 内读取本月成功入账数和未结算预占数，达线时直接拒绝，未达线时先占用一个名额。
2. `commit_api()` 在同一锁内完成 JSONL 追加与预占释放；内部使用 `_append_record_locked()`，不重入 `record()`，避免非可重入锁死锁。重复提交/释放会 fail-loud。
3. 阈值打印与 `cost_alert` 审计仍在 `CostTracker` 锁外执行；第 46 项自测实际覆盖并发审计路径。
4. `BaseAdapter.run()`：`block` 改走预占/提交，网络前阻断超额调用，成功和失败都会结算预占；`warn` 保留原 `check_limit()` + 调用后 `record()` 路径。免费 offline 仍先于阈值判断放行。
5. `cost.py` 模块说明已改为 block 原子预占/提交、warn 只告警的当前语义，不再声称竞态可接受。
6. 未改 audit 事件枚举、design 文档或其他网关模块，未读取/填写真实 API key。

## 真实验证

- 改造前基线自测：**45/45，rc=0**。
- 同一并发脚本在改造前确定性失败：20 线程、limit=10，实际 `succeeded=20 / network_calls=20 / ledger_api_calls=20`，rc=1。测试屏障保证旧实现所有线程都先完成 check，非偶然时序。
- 改造后同一脚本：`succeeded=10 / blocked=10 / network_calls=10 / ledger_api_calls=10`，预占表为空，rc=0。
- 连续 **20/20 轮**压力复跑通过，共 400 个线程调用均结束，无死锁、无超限、无预占残留。
- 完整自测：**46/46，rc=0**。第 46 项还验证 `cost_alert` 锁外写入及 `warn` 在 limit=1 时 3 次超额调用仍全部放行并入账。
- `git diff --check` 通过。
- 复现脚本、前后关键输出、环境及脚本 SHA-256 已入库：
  - `results/evidence/2026-12-17-cost-block-race-repro.py`
  - `results/evidence/2026-12-17-cost-block-race.txt`

## 边界与独立验证

- 本环境只完成 Linux / Python 3.12.11 实测；**Windows 本机尚未验证**，需独立评审运行 `cd agent-hub && PYTHONDONTWRITEBYTECODE=1 python -m agenthub.main --selftest`，确认总数 >=46、rc=0。
- 本轮关闭的是同一进程、共享同一 `CostTracker` 的线程竞态，与任务要求一致；多进程或多个独立 tracker 实例共享 JSONL 时不提供跨进程互斥，若后续采用多进程部署，需要文件锁或事务型存储，不能把本结果当作跨进程保证。
