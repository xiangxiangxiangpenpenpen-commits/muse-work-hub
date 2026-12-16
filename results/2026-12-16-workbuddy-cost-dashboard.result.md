# 实现成本看板（05，用量计数 + 阈值提醒）

- 执行：WorkBuddy 本体（local，不走 API 网关，不计费）
- 完成时间：2026-12-16 20:30
- 来源任务：`tasks/2026-12-16-workbuddy-cost-dashboard.md`
- 设计依据：`design/05-cost-model.md`（修正版）

## 交付清单

| 文件 | 改动 |
|---|---|
| `agent-hub/agenthub/cost.py` | 新增：CostTracker（记账 / 月度汇总 / 阈值判定 / 状态输出） |
| `agent-hub/agenthub/adapters.py` | 接线：`BaseAdapter.run` 作为统一记账点；`AdapterResult` 增加 tokens_in/tokens_out；`_call_api` 解析 usage；超额 block 时拒绝调用 |
| `agent-hub/agenthub/audit.py` | 扩枚举：新增 `cost_alert` 事件（06 号枚举里没有成本事件，按任务约定扩充） |
| `agent-hub/agenthub/main.py` | `--status` 增加成本看板段；selftest 扩到 25 用例（新增 22-25） |
| `agent-hub/.env.example` | 新增 COST_MONTHLY_LIMIT / COST_LIMIT_ACTION / COST_PRICE_* 配置项（无任何 API key） |

## 实现要点

### 1. 用量计数
- 落盘 `agent-hub/data/cost.jsonl`（JSONL 追加写，`data/` 已被 .gitignore 排除，`git check-ignore` 验证通过）；
- 每笔记录：ts / month / adapter / model / mode / ok / tokens_in / tokens_out / tokens / cost_yuan；
- **真实 API 调用**（mode=api）：记次数 + token（取自 OpenAI 兼容响应的 `usage.prompt_tokens` / `usage.completion_tokens`）+ 费用估算；
- **离线降级**（mode=offline，无密钥）：按 design/05 §5 只记次数，费用恒 0；
- **调用失败**：只记次数（failed_calls），不计 token、不计费（无 usage 可取）；
- **WorkBuddy 本体执行**：不走适配器代码路径，无法自动记账；`--status` 从审计日志统计 `task_claimed(adapter="workbuddy", mode="local")` 的次数展示为"本体执行 N 次（会话积分，不走 API 成本线）"，与 design/05 §5 一致。

### 2. 按月汇总
- 每条记录自带自然月键（本地时区 `YYYY-MM`），`month_summary(month)` 按月聚合，跨月自动分开算（selftest 用例 23 验证：11 月与 12 月各记一笔，两边 api_calls/tokens/费用互不混算）。

### 3. 阈值提醒（口径已在下文"确认点"写明）
- 告警线默认 **2786 次/月**（design/05 §3 修正后的保守临界点，`COST_MONTHLY_LIMIT` 可覆盖）；
- 用量 ≥ **80%**：打印 `[cost]` 警告 + 写审计日志 `cost_alert`（逼近线）；
- 用量 ≥ **100%**：默认 **只告警不阻断**（`COST_LIMIT_ACTION=warn`，design/05 未规定阻断，取保守默认）；设 `COST_LIMIT_ACTION=block` 后超额即拒——适配器返回失败（mode=blocked），**不发起网络请求**，同样写审计 `cost_alert`；
- **到量只告警还是阻断**：当前默认只告警。理由：design/05 的临界点是"是否值得自建 Webhook"的**升级判据**而非预算熔断线；且当前实际量级（每天个位数任务）距临界点三个数量级，阻断只会误伤。需要熔断时改一个环境变量即可。
- **口径换算说明**：临界点量纲是"任务/月"，实现按"API 调用次数/月"计（每任务执行+评审约 2 次，与 design/05 §3"每任务 1 次执行 + 1 次评审"一致）。2786 次调用 ≈ 1393 任务/月，落在口径 A（2438 任务）与口径 B（2786 任务）的**安全内侧**——只会提前告警，不会漏报。

### 4. 接线
- 统一记账点 = `BaseAdapter.run()`：任务执行与模型评审都经此路径，天然全部记账（含评审调用，符合"每任务 1 次执行 + 1 次评审"的口径）；
- deepseek / doubao / codex 三个适配器共用基类，无需逐个改；
- `--status` 显示：本月 API 调用数（区分失败/离线）、token、费用估算、本体执行次数、告警线、剩余额度、超额动作、当前单价；
- 审计事件 `cost_alert` 已加入 `audit.py` 的 EVENTS 枚举，字段走白名单（detail 摘要制，无 prompt/密钥）。

### 5. 单价配置
- 单价全部走环境变量（可放 `.env`），不写死在调用点：
  - `COST_PRICE_PER_1K`：通用默认单价（元/千 token）；
  - `COST_PRICE_<适配器大写>_PER_1K`：按适配器覆盖（如 `COST_PRICE_DEEPSEEK_PER_1K`）；
- 代码里的兜底默认 0.002 取自 design/05 §3 的估算（DeepSeek chat 量级），仅为占位——申请 key 后应按真实定价/账单校准（design/05 §7【待确认】）；
- `.env.example` 已列出全部配置项与默认值，**未申请、未填写任何 API key**。

## 验证

- `python -m agenthub.main --selftest` → **25/25 全过**（exit 0），其中新增：
  - [22/25] 计数累加：API/离线/失败三类计数、token 汇总、按适配器差异化计费断言；
  - [23/25] 跨月分开算：11/12 月各一笔，汇总互不混算；
  - [24/25] 阈值触发点：7 次不告警、第 8 次（80%）进告警区写审计、10 次超额 warn 放行、block 模式超额拦截、默认告警线 = 2786 断言；
  - [25/25] 单价走配置：`COST_PRICE_PER_1K` / `COST_PRICE_DEEPSEEK_PER_1K` / `COST_MONTHLY_LIMIT` / `COST_LIMIT_ACTION` 环境变量生效断言（用例内恢复现场）。
- `python -m agenthub.main --status` 实测输出成本段（本月 2026-12：API 0 次、离线降级 12 次不计费、本体执行 2 次、告警线 2786、剩余 2786）。
- 既有 21 个用例（失败重跑、DAG、幂等、审计、队列等）全部保持通过，无回归。
- `git check-ignore agent-hub/data/cost.jsonl` 命中 `.gitignore:23 data/`，账本不进 git。

## 不确定处与验证方式

1. **告警线量纲**（调用次数 vs 任务数）：见上文口径说明。若 Muse 认定应按"任务数"计，可把告警线改为 2438×2 或直接以 task_done 审计事件计数——改动集中在 `cost.py` 的 `month_summary` 一处。
2. **真实单价**：0.002/千 tok 是 design/05 的估算占位。验证方式：申请 key 后跑首个真实任务，从 cost.jsonl 的 tokens 与厂商账单对比校准 `COST_PRICE_*_PER_1K`。
3. **阻断的竞态窗口**：并发场景下判定与记账之间存在微竞态（可能略超 1-2 笔才拦）。在"告警为主"语义下可接受，未做事务级强一致；若启用 block 模式且要求严格，可后续把判定改为记录前预占。

## 给 Muse 的确认点（对应任务"给 Muse 的确认点"）

- **计数口径**：API 调用（执行+评审）全记次数与费用；离线降级只记次数不计费；本体执行走审计日志计数展示（不计费）。→ 是否认可？
- **阈值**：按修正后的保守临界点 2786 设告警线，但量纲换算为"调用次数"（≈1393 任务/月，安全内侧）。→ 是否认可？
- **到量动作**：默认只告警不阻断（warn），`COST_LIMIT_ACTION=block` 一键切熔断。→ 是否认可？
- **测试**：selftest 25/25 全过。✅
