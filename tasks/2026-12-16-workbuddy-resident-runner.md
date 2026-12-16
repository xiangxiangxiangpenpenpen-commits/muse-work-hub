# 任务：实现常驻运行器（网关一直跑着）

- 指派：workbuddy（本体执行）
- 执行模式：local（WorkBuddy 会话内直接完成，不走 API 网关）
- 来源：`PROJECT_PLAN.md` 第 5 项；现有 `--poll` 循环已在 N6 接线（自动启用队列、轮询先消费队列再 `_run`）
- 前置：N7 成本看板已落地（commit fbb7c41），`agent-hub/` 空闲，无冲突

## 要做的事

让网关在云电脑上一直跑着，不用每次手动触发：

1. **单轮异常不死进程**：`run_once` 单轮抛异常时捕获、记审计日志、退避后继续下一轮；连续失败要节流（退避设上限），不要死循环刷屏日志；
2. **健康信号**：定期写心跳（日志 + `agent-hub/data/heartbeat.json`，`data/` 不进 git）；`--status` 显示上次运行时间、连续失败次数、队列深度；
3. **云电脑启动脚本**：Windows 启动脚本（例如仓库根目录 `scripts/start-resident.cmd`）：后台跑 `python -m agenthub.main --poll`，日志写文件，崩溃自动重启（循环 + 退避）；文档里写明开机自启的做法（任务计划程序步骤），只写步骤，不替他改系统设置；
4. **干净停机**：Ctrl+C / 关闭时正常退出（处理 KeyboardInterrupt），正在跑的任务不受损（幂等表兜底）。

## 约束

- 只改 `agent-hub/` 内的实现 + 启动脚本；`design/` 文档不动；
- 接口约定对齐 DESIGN_ROADMAP 第 9 节；不要改任务/结果/评审的文件路径约定；
- 不要申请或填写任何 API key；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 代码 + 脚本提交到本仓库（commit message 带 `[skip ci]`，不要触发 Actions）；
- 结果写 `results/2026-12-16-workbuddy-resident-runner.result.md`；
- 自评写 `results/2026-12-16-workbuddy-resident-runner.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）；
- `--selftest` 全过，补测试用例：单轮异常不死进程、退避节流、心跳写盘（selftest 内置断言即可；本项目无独立 tests/ 目录）。

## 给 Muse 的确认点

- 单轮失败是否只影响本轮、不杀进程；
- 心跳与 `--status` 是否真实反映运行状态；
- 启动脚本是否开箱可用、测试是否全过。
