# 任务：实现 02/03 的前置代码改动——失败处理 + 默认评审改豆包

- 指派：workbuddy（本体执行）
- 执行模式：local（WorkBuddy 会话内直接完成，不走 API 网关）
- 来源：Muse 独立抽查的结论 + 修正后的 design/02、03（P0 前置改动已定稿）；老大 2026-12-16 16:54 定：不用 DeepSeek，改走 WorkBuddy + 豆包
- 前置：设计文档修正任务已落地（commit beaf4b2），02/03 的 P0 前置改动已写进文档

## 背景

现在 `agent-hub/agenthub/hub.py` 的 `_handle_task` 失败也写结果文件并提交（`changed=True`），后果：
- 失败任务之后永远被跳过，"B 失败 2 次后成功"这种场景不可能发生；
- "结果文件存在性等价于已成功"这个判定不成立；
- 02 的"失败节点下一轮重跑"和 03 的"failed 允许再次投递时重试"都失效。

## 要做的事

### 1. 失败处理（P0 前置，主体）
按修正后的 design/02、03 定好的方案，改 `agent-hub/agenthub/hub.py`：
- **失败不写结果文件**：失败时不产生 `results/<task>.result.md`，不参与"已完成"的去重判定（如果实现中发现必须留档，改为换名存放，并保证它不参与去重判定，在结果文件里写清楚选了哪种）；
- 失败任务下一轮可以重跑；成功任务的结果文件仍是去重依据；
- 保持 Actions 形态的幂等：同一轮里不要重复处理同一个任务；
- 相应更新 `agent-hub/agenthub/` 里的注释 / 文档里与此相关的描述。

### 2. 默认评审改豆包（顺带小改）
- 把默认评审模型从 `deepseek` 改成 `doubao`（老大已定不用 DeepSeek）。
- 验证 `--status` 显示评审模型为 `doubao`；豆包适配器无 key 时离线降级是预期行为，不用修。
- 注意：豆包 API key 还没配，改的只是默认配置；不要为此去申请或填写任何 key。

## 约束

- 只改 `agent-hub/` 内的实现与相关配置；`design/` 文档不动（有出入先在结果文件里写清楚，不要顺手改文档）；
- 接口约定对齐 DESIGN_ROADMAP 第 9 节；不要改任务/结果/评审的文件路径约定；
- 不确定处在结果文件里标注并附验证方式。

## 交付

- 代码提交到本仓库 `agent-hub/`（commit message 带 `[skip ci]`，不要触发 Actions）；
- 结果写 `results/2026-12-16-workbuddy-failure-handling.result.md`；
- 自评写 `results/2026-12-16-workbuddy-failure-handling.review.md`（0–40 分，≥24 PASS，格式照之前的评审文件）；
- `--selftest` 全过，并补一个"失败任务下一轮重跑"的测试用例（selftest 内置断言即可；本项目无独立 tests/ 目录，如有不同请在结果文件里说明）。

## 给 Muse 的确认点

- 失败任务是否真的能重跑（跑两轮验证）；
- 成功任务是否仍被正确去重（不重复做）；
- 默认评审是否已是 doubao；
- 测试是否全过。
