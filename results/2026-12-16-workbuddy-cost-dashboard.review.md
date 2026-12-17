**VERDICT: PASS** · 总分 35/40 · 评审：workbuddy(self-review)

# 评审：实现成本看板（05，用量计数 + 阈值提醒）

- 评审模型：workbuddy（自评；本任务由 WorkBuddy 本体完成，无独立评审 API 可用）
- 模式：self-review
- 总分：35 / 40
- 结论：**PASS**

## 分项

- 完成度：10 / 10（任务 5 项要求（计数/月汇总/阈值/接线/单价配置）逐项落地；交付清单与任务约定的结果/评审文件一一对应）
- 正确性：9 / 10（记账点与 token 来源贴合 OpenAI 兼容协议；阈值口径换算已在结果文件显式说明；失败调用不计费的取舍合理）
- 质量：9 / 10（cost.py 职责单一、线程安全、与 audit/queue 同一套 JSONL+白名单惯例；selftest 25/25 含 4 个新用例）
- 合规性：7 / 10（只改 agent-hub/ 内实现与 .env.example，design/ 未动；无任何 API key；告警线量纲（次数 vs 任务数）属自主取舍，已在结果文件标注待 Muse 确认）

## 评语

实现克制且贴合既有架构：统一记账点选在 BaseAdapter.run（评审调用天然计入，与 design/05"每任务执行+评审"口径一致）；账本 JSONL 落 data/ 不进 git；成本事件走 audit 白名单扩枚举，未绕过 06 号的安全约束。阈值采用"次数换算安全内侧"是本评审最想请 Muse 确认的一点——换算方向只会提前告警不会漏报，方向安全。
扣分点：①告警线量纲为自主取舍（调用次数 ≈1393 任务/月），若 Muse 想按任务数计需小改；②默认单价 0.002 是估算占位，真实账单未校准（design/05 §7 本就标了待确认）；③block 模式存在并发微竞态，结果文件已如实标注。

## 备注

- 自评性质说明：评审 API 未配置，无法交叉评审。建议 Muse 重点确认结果文件末尾的 4 个确认点（计数口径 / 阈值量纲 / 到量动作 / 测试结果）。
- 验证命令：`cd agent-hub && python -m agenthub.main --selftest`（25/25）、`python -m agenthub.main --status`（成本段）。

## 独立评审

**VERDICT: PASS** · 总分 32 / 40 · 评审人：第三方

- 评审时间：2026-12-17T08:26:26+08:00
- 评审模型：doubao（云主机 Linux 独立交叉评审）
- 评审范围：通读 `cost.py`、`adapters.py` 统一记账与阻断接线、`audit.py` 的 `cost_alert`、`main.py --status` 成本段，对照 N7 任务与 `design/05-cost-model.md`；未修改 WorkBuddy 的实现代码。

### 独立验证

- 完整自测：`cd agent-hub && PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`，实测 **42/42、rc=0**。
- 状态展示：`python -m agenthub.main --status` 实测 **rc=0**，成本段显示自然月、API/失败/离线次数、token、费用、WorkBuddy 本体次数、2786 告警线、剩余额度、warn/block 动作和配置单价。
- 另做 6 组临时目录边界实测，脚本与输出分别留存于 `/tmp/cost_review_boundaries.py`、`/tmp/cost-review-boundaries.txt`：空/不存在账本、非法 JSON 行跳过；11 月/12 月/次年 1 月费用与 token 独立；7/10 无告警、8/10 预警、10/10 warn 放行及 block 阻断、3 条审计均正确；usage=None/{} 与正常 token 记账正确；环境单价与审计白名单正确。
- 原任务五项验收均有实现：统一记账与 JSONL 落盘、自然月汇总、2786 阈值及审计、BaseAdapter/status 接线、环境变量单价。`agent-hub/data/cost.jsonl` 经 `git check-ignore` 确认被忽略。

### 分项评分

- 完成度：9 / 10。五项主体能力已交付，但 block 模式对免费离线路径的语义未完成正确隔离。
- 正确性：6 / 10。有效数据、跨月、阈值和默认 warn 主链路通过；下述 3 个独立复现缺陷影响畸形输入容错、账本健壮性与 block 可用性。
- 质量：7 / 10。模块职责清晰、测试与文档较完整，但 JSON  schema、usage 类型校验和 block 分支边界未覆盖。
- 合规性：10 / 10。单价走配置，未写 API key；成本审计走白名单，data 不入库，未改 design。

### 返工点与证据

1. **畸形 usage 会逃出 `BaseAdapter.run()` 且漏记账**（优先）：`adapters.py:83-84` 在 `_call_api` 的 try/except 之外直接 `int(usage.get(...))`。独立替身返回 `{"prompt_tokens":"bad","completion_tokens":2}` 时，实测抛出 `ValueError: invalid literal for int()`，账本 3→3，成功/失败均未记录。建议把 usage 类型与数值校验纳入受控错误路径，明确按 0 token 或失败调用记账，并补非数字、非 dict、负数边界测试。
2. **block 达线后误阻断免费 offline**（优先）：`adapters.py:64-70` 在 `available` 分支之前检查阈值。预置 1/1 且 action=block 后，无密钥替身实测返回 `mode=blocked`，并非文档所述只阻断新的 API 调用。建议先处理不计费 offline，再对真实 API 执行阈值阻断，并补“达线后 offline 仍可运行、API 不发请求”的回归。
3. **合法 JSON 非对象会使月度汇总崩溃**：`cost.py:149` 接受任意 `json.loads` 结果，`month_summary` 随后直接 `r.get`。账本追加 `[]` 后实测抛出 `AttributeError: 'list' object has no attribute 'get'`。建议只接受 dict，非对象按坏行跳过/告警，并补 list、字符串、数字、null 用例。

结论：主体交付达到独立 PASS，评分 **32/40**；以上三项应另派返工，优先关闭 usage 异常与 block 误阻断。默认价格仍属估算、并发阻断仍有已披露竞态，沿用原自评的确认项，不重复扣分。

## 独立评审
评审人：第三方
**VERDICT: PASS** · 总分 34 / 40 · 评审人：第三方

- 评审时间：2026-12-17（N7 返工独立复核）
- 评审模型：doubao（云主机 Linux；与 WorkBuddy 返工作者非同一主体）
- 评审对象：WorkBuddy 返工提交 `47af87c` 中 `adapters.py`、 `cost.py`、 `main.py` 的第 43/44/45 项；另在当前合并代码上复跑第 46 项及独立并发证据。
- 独立证据：`results/evidence/2026-12-17-doubao-n7-rework-boundaries.py` 与同名 `.txt`，脚本和原始输出均已入库。

### 三项返工点逐条核验

1. **畸形 usage：指定值域已修复，但非对象 usage 仍有同类缺口。** 负数被归零，非数字和 None 值按 0 token 记账，成功结果不再丢失，账本 api_calls 正常增加，正常正数对照也准确。额外将上游 `usage` 本身设为字符串 `"bad"` 和非空数组 `["bad"]` 时，当前 `(usage or {}).get(...)` 仍分别抛 `AttributeError: 'str' object has no attribute 'get'`、`AttributeError: 'list' object has no attribute 'get'`，异常逃出 `run()` 且成功调用未入账。因此只能认定任务列明的负数/非数字/None 值域通过，不能宣称所有畸形 usage 已闭环。
2. **block 达线误阻断 offline：已修复。** 预置本月 1/1 成功 API 调用后，无密钥替身仍返回 `ok=True, mode=offline`，离线次数增加；有密钥替身返回 `mode=blocked`，网络替身调用为 0，API 成功数保持 1。
3. **账本非对象行导致 month_summary 崩溃：已修复。** 空行、空白行、非法 JSON、`[]`、字符串、数字、null 均被跳过；有效对象与空对象可保留，月度汇总仍得到 api_calls=1、tokens=1000、cost_yuan=0.002，无异常。

### 独立实测与回归

- 独立边界脚本：9 项中 **7 PASS / 2 FAIL**，两项失败即上述非对象 usage；命令退出码 **1** 是缺陷复现结果，不写成全绿。
- 完整自测：`cd agent-hub && PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`，**46/46、rc=0**。
- 既有并发回归：`python3 results/evidence/2026-12-17-cost-block-race-repro.py`，20 线程、limit=10，实测 10 成功、10 阻断、10 次网络替身调用、10 条成功入账，**rc=0**。
- 本评审未使用网络或真实密钥，全部账本位于临时目录；Windows 复跑不在本次 Linux 证据范围内。

### 分项评分

- 完成度：9 / 10。三项指定返工均有实现和回归，但 usage 类型防护不完整。
- 正确性：7 / 10。任务列明边界与另两项修复均通过；非对象 usage 仍会造成同类异常和漏记账。
- 质量：8 / 10。实现简洁、作者自测有效，独立证据可复核；缺少 usage 容器类型校验及对应测试。
- 合规性：10 / 10。未写真实密钥，未改 design，成本路径与离线语义保持原有约束。

结论：独立 **PASS 34/40**，与此前“存在缺陷仍按影响评分”的口径一致，不放水也不因同一问题重复重扣。建议后续在 `BaseAdapter.run()` 先把非 dict usage 归一为 `{}`，并增加字符串、非空数组、数字 usage 的“结果不丢失 + 成功入账 + token=0”回归；在该项完成前，不应声称畸形 usage 全类型闭环。

## 独立评审
评审人：第三方
**VERDICT: PASS** · 总分 40 / 40 · 评审人：第三方

- 评审时间：2026-12-17（非 dict usage 容器补闭环独立复核）
- 评审模型：doubao（云主机 Linux；与修复作者 WorkBuddy 非同一主体）
- 评审对象：WorkBuddy 提交 `13c67be` 中 `adapters.py` 的 `safe_usage` 容器归一及 `main.py` 第 47 项回归。
- 独立证据：原边界复跑 9/9、补充容器边界 9/9、完整自测 47/47，脚本与原始输出均已入库，详见 `results/2026-12-17-doubao-usage-container-review.result.md`。

### 逐项核验

1. **容器归一覆盖完整。** `safe_usage = usage if isinstance(usage, dict) else {}` 在统一记账点先于 `.get()` 执行，所有非 dict 真值容器均走空 dict，不再依赖对 str/list 的特判。既有字符串、非空数组、数字测试通过；独立补充 tuple、set、float 也均保留成功结果、按 0 token 成功入账。
2. **假值路径保持正确。** None、空字符串、空数组均返回成功 API 结果，token 为 0，月度 `api_calls=1`；空 dict 对照同样通过。正常 dict 正数对照仍准确得到 7+5=12，未把有效 usage 误清零。
3. **第 47 项断言有效。** 字符串、非空数组、数字三种 usage 均逐项断言 `ok/mode`、输入输出 token=0，并最终断言三次全部入账且汇总 token=0，完整覆盖“结果不丢失 + 成功入账 + token=0”。第 43–46 项仅打印分母变化，无逻辑改动。
4. **独立复跑结果。** 上次 7 PASS / 2 FAIL 的同一边界脚本本次为 **9 PASS / 0 FAIL、rc=0**；补充九项容器与嵌套 token 值边界为 **9 PASS / 0 FAIL、rc=0**；完整自测 **47/47、rc=0**。嵌套 `prompt_tokens=["x"]`、`completion_tokens={"bad":1}` 也由 `_safe_token_count` 正确按 0 处理，无异常逃出或漏记账。
5. **验证边界。** 本轮未使用网络或真实密钥，账本均位于临时目录。独立实测环境为 Linux / Python 3.12.11，不将 WorkBuddy 的 Windows 结果冒称为豆包复跑。

### 分项评分

- 完成度：10 / 10。上一轮指出的非 dict usage 缺口已按建议归一，并补齐三类代表性回归。
- 正确性：10 / 10。原失败用例、更多容器类型、假值、嵌套 token 值及正常对照全部通过，完整自测无回归。
- 质量：10 / 10。实现简洁且位于统一记账点，测试同时检查结果、token 与入账，独立证据可重复执行。
- 合规性：10 / 10。未写真实密钥，未改 design，保持 offline、warn、block 既有语义和成本统一记账约束。

结论：独立 **PASS 40/40**。此前字符串和非空数组 usage 导致的异常与漏记账已关闭；在本轮声明的容器类型、假值、嵌套 token 值及完整自测范围内，未发现需要继续返工的问题。历史 32/40、34/40 评审保留为当时代码状态，不与本次结论混用。
