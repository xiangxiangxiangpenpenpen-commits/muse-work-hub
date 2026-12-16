# 任务：实现 v0.2 增强 — 04 号文档的三个 Muse 接收端增强项

- 指派：workbuddy（本体执行）
- 执行模式：local（WorkBuddy 会话内直接完成，不走 API 网关）
- 来源：`design/04-muse-receiver.md`（方案 B 已定稿）；`results/2026-12-16-codex-design.result.md` 自评 PASS 36/40，Muse 已阅
- 前置：Codex 设计任务已由 WorkBuddy 认领完成，六份 design/ 文档已入库

## 要做的事

按 `design/04-muse-receiver.md` 的方案 B，把三个增强项做到网关代码里：

1. **INDEX.md 索引**：按 04 文档约定生成任务 / 结果 / 评审的索引文件，每次跑完更新；
2. **commit message 可扫读**：网关自动提交的结果 / 评审 commit，message 里带上任务名 + VERDICT + 分数，一眼能看出来；
3. **VERDICT 结论头**：评审文件（`*.review.md`）开头统一放 `**VERDICT: PASS/FAIL** · 总分 x/40` 一行。

同时验证上一轮的改动能跑通：豆包适配器、默认评审 deepseek（commit 23d094a 里加的），跑单元测试与 `--selftest`，都要通过。

## 约束

- 只改 `agent-hub/` 内的实现与相关配置；`design/` 文档不动；
- 接口约定对齐 DESIGN_ROADMAP 第 9 节（任务 / 结果 / 评审 / 状态文件路径、BaseAdapter 接口不变）；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 代码提交到本仓库 `agent-hub/`（commit message 带 `[skip ci]`，不要触发 Actions——网关还不能自动跑这个任务）；
- 结果写 `results/2026-12-16-workbuddy-v02-enhance.result.md`；
- 自评写 `results/2026-12-16-workbuddy-v02-enhance.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）。

## 给 Muse 的确认点

- 三个增强项是否都落地可用（INDEX 能扫读、commit message 带结论、评审文件有 VERDICT 头）；
- 测试是否全过（单元测试 + selftest）。
