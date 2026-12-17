# 结果：WorkBuddy 非 dict usage 容器修复独立评审

- 评审对象：WorkBuddy 提交 `13c67be` 中 `agent-hub/agenthub/adapters.py` 的 usage 容器归一，以及 `main.py` 第 47 项回归。
- 独立结论：**PASS 40 / 40**。此前 `usage="bad"` 与 `usage=["bad"]` 两项失败现已通过，任务指定边界和补充边界均未发现遗留功能缺口。
- 本轮只进行独立评审、验证与证据入库，未修改 WorkBuddy 的网关实现。

## 1. 代码核验

`BaseAdapter.run()` 在统一记账点使用：

`safe_usage = usage if isinstance(usage, dict) else {}`

随后仅从 `safe_usage` 读取 `prompt_tokens` 与 `completion_tokens`，token 值继续经 `_safe_token_count` 容错。该结构对所有非 dict 真值容器统一归一，不依赖 str/list 等个别类型分支；None、空字符串、空数组等假值也进入同一空 dict 路径。正常 dict 的正数 token 对照未受影响。

第 47 项自测依次使用字符串、非空数组和数字 usage，并逐项断言：

1. 返回结果为成功 API 结果；
2. 输入、输出 token 均为 0；
3. 三次调用全部成功入账，月度 `api_calls=3`；
4. 月度汇总 `tokens=0`。

因此该测试真实覆盖“结果不丢失 + 成功入账 + token=0”，不是只检查函数不抛异常。第 43–46 项仅同步打印分母，未改变既有测试逻辑。

## 2. 独立实测

环境：云主机 Linux，Python 3.12.11；未访问网络、未配置真实 API key，账本均位于临时目录。

| 验证 | 实际结果 | 退出码 |
|---|---:|---:|
| 既有 `2026-12-17-doubao-n7-rework-boundaries.py` | **9 / 9 PASS** | 0 |
| 本轮补充容器边界脚本 | **9 / 9 PASS** | 0 |
| 完整 `agenthub.main --selftest` | **47 / 47 PASS** | 0 |

既有九项包括负数、非数字、None、正常正数、字符串 usage、非空数组 usage、block 达线时 offline 放行和非对象账本容错。上次失败的两项现已全部通过。

补充九项覆盖：

- 非 dict tuple、set、float；
- None、空字符串、空数组；
- 空 dict 对照；
- `prompt_tokens` 为数组、`completion_tokens` 为对象的嵌套容器值；
- 正常 dict 正数对照 7+5=12。

每项补充测试均同时断言成功文本保留、API 模式、token 数、网络替身恰好调用一次、成功入账一次及月度 token 汇总，未发现回归。

## 3. 证据

- 原边界脚本：`results/evidence/2026-12-17-doubao-n7-rework-boundaries.py`
- 原边界本次输出：`results/evidence/2026-12-17-doubao-usage-container-original.txt`
- 补充脚本：`results/evidence/2026-12-17-doubao-usage-container-extra.py`
- 补充输出：`results/evidence/2026-12-17-doubao-usage-container-extra.txt`
- 完整自测原始输出：`results/evidence/2026-12-17-doubao-usage-container-selftest.txt`

脚本 SHA-256（按 **LF 归一化内容**计算，即先将 `\r\n` 转为 `\n`，避免 Windows CRLF 工作树产生假差异）：

- 原边界脚本：`cf0b8be033478171787adbfbae62e2039c52c35bae4627b9258e62b3692e4e31`
- 补充脚本：`84f2d762c1e02ceae3063a654e741e6df03eafd003a97681c1937c27c8a096a7`

## 4. 边界说明

本轮独立实测为 Linux 结果，不冒称已在 Windows 复跑。任务中 WorkBuddy 的 Windows 9/9 结果仅作为作者既有证据参考，不替代上述独立实测。

在本次任务授权的 JSON 上游 usage 容器、假值、嵌套 token 容器及既有成本回归范围内，未发现需要继续返工的问题。独立评审已追加到 `results/2026-12-16-workbuddy-cost-dashboard.review.md`，未覆盖历史 32/40、34/40 评审链。
