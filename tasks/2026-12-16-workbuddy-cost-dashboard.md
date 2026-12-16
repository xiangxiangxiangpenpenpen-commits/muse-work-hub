# 任务：实现成本看板（05，用量计数 + 阈值提醒）

- 指派：workbuddy（本体执行）
- 执行模式：local（WorkBuddy 会话内直接完成，不走 API 网关）
- 来源：`design/05-cost-model.md`（修正版，临界点约 2786/月，约 2438；原 500/月 是错的，已修正）
- 前置：N6 文件队列已落地（commit 628ae42）；06 安全审计已落地

## 要做的事

按修正后的 `design/05-cost-model.md`，在 `agent-hub/` 里实现成本看板：

1. **用量计数**：新增 `agenthub/cost.py`，记录每次 API 适配器调用（adapter / model / tokens / 费用估算 / 时间）；记录落盘 `agent-hub/data/`（已被 `.gitignore` 排除，不进 git）；本地本体执行不计费，但可记次数（按文档定）；
2. **按月汇总**：按自然月汇总用量与费用，跨月自动分开算；
3. **阈值提醒**：按修正后的临界点（约 2786）设告警线，接近时告警（写日志 + `--status` 显示）；到量时只告警还是阻断新的 API 调用，按文档定并在结果文件里写明；
4. **接线**：各 API 适配器（doubao / deepseek / codex）走统一记账点记一笔；`--status` 显示本月用量与剩余额度；阈值告警记审计日志（06 号事件枚举里有就复用，没有就扩）；
5. **单价配置**：费用单价放配置文件（`.env` 或 config），不写死在代码里；不写任何 API key。

## 约束

- 只改 `agent-hub/` 内的实现与相关配置；`design/` 文档不动；
- 接口约定对齐 DESIGN_ROADMAP 第 9 节；不要改任务/结果/评审的文件路径约定；
- 不要申请或填写任何 API key；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 代码提交到本仓库 `agent-hub/`（commit message 带 `[skip ci]`，不要触发 Actions）；
- 结果写 `results/2026-12-16-workbuddy-cost-dashboard.result.md`；
- 自评写 `results/2026-12-16-workbuddy-cost-dashboard.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）；
- `--selftest` 全过，补测试用例：计数累加、跨月分开算、阈值告警触发点、单价走配置（selftest 内置断言即可；本项目无独立 tests/ 目录）。

## 给 Muse 的确认点

- 计数是否只记 API 调用、本地执行是否只记次数；
- 阈值告警是否按修正后的 2786 临界点；
- 测试是否全过。
