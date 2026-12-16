# 网关认领感知扫描结果

## 实现位置与范围

任务原文的 `tools/hub.py` 是旧路径；实际 `scan_tasks()` 位于 `agent-hub/agenthub/hub.py`，旧自测位于 `agent-hub/agenthub/main.py`，本次按真实代码位置修改。

- `scan_tasks(worker=None)` 保持原无参调用兼容；`worker` 缺省时读取 `HUB_WORKER`。
- 未配置执行者身份时，所有活跃锁都按“他人”处理，安全跳过，不重复派发。
- 动态复用仓库 `tools/claim.py` 的 `read_claim()/is_active()`，不复制过期判断逻辑。
- `ParsedTask` 新增 `claimed / claimed_by / claim_status / claim_expires_at`，保留下来的任务能直接携带认领状态。
- 只读 `.claim.json`，不创建、续期、改写或删除任何锁。

## 行为矩阵

| 场景 | scan_tasks 行为 |
|---|---|
| 他人活跃锁 | 设置认领信息后记录跳过日志/审计，不返回该任务，因此不会进入 DAG 派发 |
| 自己的活跃锁 | 正常返回；`claimed=True`、`claim_status=own`，保留 holder 与 expires |
| 过期锁 | 正常返回；`claimed=False`、`claim_status=expired`，不删除旧锁 |
| 无锁 | 原行为不变；`claimed=False`、`claim_status=none` |
| 损坏/无法判断的锁 | fail closed：告警并安全跳过，避免状态不明时重复执行 |

本次没有实现 front-matter 状态识别，也没有修改 DAG、适配器、结果去重或执行逻辑。

## 自测与回归

1. 首次旧基线：退出 1。原因是既有第 35 项把批处理合法 `%%I` for-loop 变量误报为未闭合 `%VAR`，与认领扫描无关。
2. 仅修自测断言：正则增加对 `%%I` 的排除，仍抓单独未闭合的 `%VAR`；不改批处理或运行时代码。随后旧基线 **36/36、rc=0**。
3. 新增第 37 项临时仓库测试，覆盖他人活跃锁、自己的活跃锁、过期锁、无锁、损坏锁；还验证空执行者安全跳过及 `HUB_WORKER` 默认识别。
4. 新测试逐字节比较扫描前后所有锁文件，确认完全未变。
5. 最终 `PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`：**37/37、rc=0**。
6. 真实仓库只读复测：豆包身份能看到本任务且状态为 `own`；WorkBuddy 身份会跳过本任务；真实锁文件 1 个，扫描前后完全一致。

输出留档：`/tmp/claim-aware-baseline.txt`、`/tmp/claim-aware-baseline-repaired.txt`、`/tmp/claim-aware-selftest.txt`、`/tmp/claim-aware-real-repo.txt`。

## 边界与技术建议

`scan_tasks()` 提供的是只读认领快照，不是原子执行锁；扫描之后、真正执行之前，工人仍必须通过 `claim.py` 完成原子认领，才能消除“扫描后另一人刚好认领”的竞态。本任务按范围只接扫描层，不把后续 front-matter 状态识别或执行前认领混入本次改动。
