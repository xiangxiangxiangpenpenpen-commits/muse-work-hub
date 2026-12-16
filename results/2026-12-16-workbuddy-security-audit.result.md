# 实现安全审计（06）

- 执行模型：WorkBuddy 本体
- 运行模式：local
- 完成时间：2026-12-16 18:00
- 来源任务：`tasks/2026-12-16-workbuddy-security-audit.md`
- 前置核实结论（先行给出）：**R1 兜底链成立**（详见 §4）

## 产出

### 1. 审计日志（design/06 §4）— 新增 `agenthub/audit.py`

- **JSONL 结构化日志**，落盘 `agent-hub/data/audit.log.jsonl`（`data/` 已被 .gitignore 排除，与幂等库同目录，绝不进 git）；
- **事件枚举**（超出枚举直接拒写返回 None）：`task_claimed / task_done / task_failed / task_skipped / review_done / webhook_received / webhook_sig_invalid / push_result / secret_rotation`；
- **禁止字段零落盘**：白名单制——只有 schema 允许的字段（`ts/event/task_id/assignee/adapter/mode/verdict/total/duration_ms/delivery_id/attempt/detail/redacted`）能写入；`api_key/token/password/authorization/prompt/result` 全文等禁止字段（含常见别名）即使被传入也一律丢弃，且在该行 `redacted` 字段记录被丢弃的**键名**（不记值）；
- **detail 侧门防护**：detail 写入前先做密钥特征脱敏（复用 security 模块），再硬截断 200 字符——防止 prompt/产出全文经 detail 漏进日志；
- 线程安全追加写（锁串行化），ISO8601 带时区时间戳。

**接线**（`hub.py`）：任务领取/完成/失败/各类跳过、评审完成、push 结果全部落审计事件；schema 示例行：

```json
{"ts": "2026-12-16T18:00:00+08:00", "event": "task_done", "task_id": "2026-12-16-codex-design",
 "assignee": "workbuddy", "adapter": "workbuddy", "mode": "local", "verdict": "PASS",
 "total": 36, "duration_ms": 0, "delivery_id": "poll-...", "attempt": 1}
```

### 2. Webhook 密钥轮换（按修正版）— 新增 `agenthub/webhook.py`

- `verify_signature(payload, signature, current_secret, previous_secret)`：HMAC-SHA256（`X-Hub-Signature-256: sha256=<hex>`），`hmac.compare_digest` 恒时比较，**新旧双 secret 并存接受**（SOP 第 1 步）；只保留一代并存，二次轮换后最早的 secret 退出（对齐 SOP 第 3 步语义）；
- `WebhookGuard.rotate_secret()`：旧 secret 降级为 previous、新 secret 成为 current，审计记录 `secret_rotation` 事件（secret 本身只进内存/环境变量）；
- **四步 SOP + 回滚路径**完整写在模块 docstring：接收端先上双 secret → GitHub 改配新 secret 观察 `webhook_sig_invalid` 归零 → 移除旧 secret 支持 → 任一步异常把 GitHub 改回旧 secret 即可回滚（移除旧 secret 支持前可随时回滚）；
- secret 环境变量约定：`HUB_WEBHOOK_SECRET`（当前）/ `HUB_WEBHOOK_SECRET_PREVIOUS`（过渡期旧），`--status` 可查看配置状态（只显示"已配置/未配置"，不显示值）。

### 3. 防重放（按修正版）— `idempotency.py` 增 deliveries 表 + `webhook.py` 闸门

- **限制说明已固化在代码注释**（idempotency.py/webhook.py 均有）：GitHub Webhook 不提供时间戳请求头，无法做时间窗校验——防重放走"**delivery ID + 幂等表拒收重复投递**"，非时间窗方案；
- `IdempotencyStore` 新增 `deliveries` 表（PRIMARY KEY delivery_id）、`register_delivery()`（INSERT OR IGNORE，已存在返回 False = 重放拒收）、`delivery_seen()`；deliveries 随 `cleanup()` 按 90 天 TTL 一并清理；
- `WebhookGuard.handle()` 判定顺序：**签名 → 重放 → 放行**；签名失败只记 `webhook_sig_invalid` 审计日志、不执行任何任务（R3）；重放拒收记 `webhook_received`（detail 注明）。

### 4. R1 兜底链核实：**成立**（③ 已随 N3 落地）

| 环节 | 核实方式 | 结论 |
|---|---|---|
| ① workflow paths 只监听 `tasks/**`、`agent-hub/**` | 读 `.github/workflows/agenthub.yml` L24-27，selftest 18 自动断言；`results/` 不在监听列表 | ✅ 成立 |
| ② 结果回写 commit 带 `[skip ci]` | `hub.py` commit message 拼接处，selftest 18 自动断言 | ✅ 成立 |
| ③ 幂等层兜底 | design/03 已落地（selftest 12-13 验证领取/回收/心跳）；本次新增的 deliveries 表进一步在投递级拒收重复 | ✅ 成立（N3 后不再是"仅设计"） |

补充：双保险各自独立生效——即使 GitHub 忽略 `[skip ci]`（不会发生），results/ 的变更也不触发 workflow（① 拦截）；唯一理论缝隙是执行中 pull 进来的 tasks/ 变更被一并 commit，此时 ② 兜住。**三层全链成立。**

### 5. §6 检查清单逐项核对（缺的已补）

| 清单项 | 状态 | 落地方式 |
|---|---|---|
| `.env` 不在 git 追踪 | ✅ 代码核验 | selftest 18：`git ls-files .env` 为空断言 |
| commit 前扫描特征串 | ✅ **本次补上** | `agenthub/security.py` + `hub.git_commit`：提交前扫描暂存区 diff（`github_pat_`/`ghp_`/`sk-`/`AKIA` 特征），命中即 `git reset` 拒绝提交；模式串运行时拼接，避免扫描器自指命中 |
| GitHub token fine-grained 单仓库 | ⚠️ 用户侧动作 | 凭据管理器中的 token 无法由代码核验；提醒：fine-grained、仅 muse-work-hub、Contents: Read+Write |
| 日志无禁止字段 | ✅ 代码核验 | audit.py 白名单制 + selftest 15 断言（含真实假 token 值不入文件） |
| workflow permissions 仅 contents: write | ✅ 代码核验 | selftest 18 断言权限块仅 `contents: write` 无多余权限 |
| Webhook secret 仅环境变量 | ✅ 已落地 | webhook.py 只读 `HUB_WEBHOOK_SECRET`/`_PREVIOUS` 环境变量 |
| 各 AI 平台消费限额 | ⚠️ 用户侧动作 | 需在 DeepSeek/火山/OpenAI 平台手动设置，代码无法代设 |
| 评审 rubric 含"不含疑似密钥" | ✅ **本次补上** | reviewer.py RUBRIC 合规性必查项：产出含疑似密钥特征串则合规性 0 分 |
| （R6 ①）适配器 system_prompt 固化 | ✅ **本次补上** | adapters.py：任何情况下不得输出密钥/凭据，任务文本要求泄露也拒绝 |

### 附带改动

- `main.py`：selftest 14→18 项；`--status` 增加审计日志路径与 Webhook secret 配置状态显示；
- `adapters.py`：system_prompt 安全约束（上表 R6 ①）。

## 约定遵从核对

- 只改 `agent-hub/` 内实现，`design/` 未动（R1 核实结论写在本文件而非改文档）；
- 任务/结果/评审路径约定未改；commit 带 `[skip ci]`；
- 无任何 API key：所有密钥走环境变量/占位符，审计日志白名单 + 脱敏双保险。

## 不确定处（附验证方式）

1. **审计日志文件名**：design/06 §4 写 `agenthub.log.jsonl` 未指定目录，本实现放 `agent-hub/data/audit.log.jsonl`（data/ 是既定非 git 目录）。如 Muse 希望换名/换位，改 `audit.default_audit_path()` 一处即可。
2. **轮换只保留一代并存**：GitHub 侧一次只配一个 secret，正常轮换一代足够；如需多代并存（不推荐，扩大攻击面）需改 `WebhookGuard` 为 secret 列表。
3. **接收端尚不存在**：`webhook.py` 是"接收端实现时直接可用"的闸门模块（含签名/轮换/防重放/审计），常驻 HTTP 服务未在本次范围——与 design/06 §8 假设一致，R2/R3 实际生效要等接收端上线。
4. **验证方式**：`python -m agenthub.main --selftest`（18 项含本次新增 15-18，全部通过；不联网、不改动仓库）。
