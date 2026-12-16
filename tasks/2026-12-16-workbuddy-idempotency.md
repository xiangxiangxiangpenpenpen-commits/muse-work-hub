# 任务：实现幂等 SQLite（03）

- 指派：workbuddy（本体执行）
- 执行模式：local（WorkBuddy 会话内直接完成，不走 API 网关）
- 来源：`design/03-idempotency.md`（修正版，commit beaf4b2 已落地）
- 前置：N1 失败处理改动已落地；设计文档修正任务已落地

## 要做的事

按修正后的 `design/03-idempotency.md`，在 `agent-hub/` 里实现幂等存储：

1. 标准库 SQLite（WAL 模式 + 事务）做投递记录；
2. 双键 `(delivery_id, task_id)` 去重；
3. reclaim 机制按修正版实现（超时 600 秒、reclaim 的 SQL、claimed 超时后可回收；心跳刷新 updated_at 防误回收）；
4. 数据库文件位置按修正版定好（`agent-hub/data/idempotency.db`）；`.gitignore` 已有 `*.db` / `*.db-shm` / `*.db-wal` / `data/`，核对一下还在；
5. Actions 形态仍靠结果文件存在性幂等（修正版里写明的取舍，保持）。

## 约束

- 只改 `agent-hub/` 内的实现与相关配置；`design/` 文档不动；
- 接口约定对齐 DESIGN_ROADMAP 第 9 节；不要改任务/结果/评审的文件路径约定；
- 与并行的 N2 任务（DAG 编排）都在 `agent-hub/` 里改代码：先做完一个并提交，再做下一个，不要同时改同一文件不提交；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 代码提交到本仓库 `agent-hub/`（commit message 带 `[skip ci]`，不要触发 Actions）；
- 结果写 `results/2026-12-16-workbuddy-idempotency.result.md`；
- 自评写 `results/2026-12-16-workbuddy-idempotency.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）；
- `--selftest` 全过，补测试用例：重复投递去重、claimed 超时回收、数据库文件不被 git 提交（selftest 内置断言即可；本项目无独立 tests/ 目录）。

## 给 Muse 的确认点

- 重复投递是否去重；
- 崩溃残留的 claimed 行是否能被回收；
- 数据库文件是否进了 `.gitignore`；
- 测试是否全过。
