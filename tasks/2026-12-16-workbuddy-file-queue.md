# 任务：实现文件队列（01，常驻模式用）

- 指派：workbuddy（本体执行）
- 执行模式：local（WorkBuddy 会话内直接完成，不走 API 网关）
- 来源：`design/01-queue.md`（修正版，commit beaf4b2 已落地；合计已修正为内存 21、Redis 23）
- 前置：01 是六份设计里最后一份还没落地的；02/03/04/06 都已实现，05 是决策框架不用写代码

## 要做的事

按修正后的 `design/01-queue.md`，在 `agent-hub/` 里实现文件队列：

1. **零依赖 JSONL 文件队列**：起步方案，不引新依赖；队列文件放 `agent-hub/data/`（已被 `.gitignore` 排除，不进 git）；
2. **接口**：按 01 号文档的 Protocol 五方法实现（入队 / 出队 / 确认 / 重回队列 / 长度等，以文档为准）；
3. **消费位点与 in-flight 集合**：记录消费位点与在途任务，崩溃重启后能续跑、不丢不重（与 03 号幂等表配合，重复投递仍去重）；
4. **只服务常驻模式**：Actions 形态不需要队列——队列只在常驻（--poll / 长驻）模式下启用，Actions 模式保持现有行为不变（`run_once` 不走队列）；
5. **升级路径留口子**：Redis Stream 是升级方向，只需在文档/注释里写明切换点，不用实现 Redis。

## 约束

- 只改 `agent-hub/` 内的实现与相关配置；`design/` 文档不动；
- 接口约定对齐 DESIGN_ROADMAP 第 9 节；不要改任务/结果/评审的文件路径约定；
- 不要申请或填写任何 API key；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 代码提交到本仓库 `agent-hub/`（commit message 带 `[skip ci]`，不要触发 Actions）；
- 结果写 `results/2026-12-16-workbuddy-file-queue.result.md`；
- 自评写 `results/2026-12-16-workbuddy-file-queue.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）；
- `--selftest` 全过，补测试用例：入队出队顺序、崩溃续跑（位点恢复）、in-flight 任务重回队列、Actions 模式不走队列（selftest 内置断言即可；本项目无独立 tests/ 目录）。

## 给 Muse 的确认点

- 队列是否只在常驻模式启用、Actions 行为是否没变；
- 崩溃后续跑是否不丢不重；
- 测试是否全过。
