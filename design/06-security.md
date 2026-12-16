# 06 · 安全加固设计

> 主题：v0.2+ 安全方案，守住"密钥零落盘"原则
> 性质：design-only · 作者：WorkBuddy（本体认领） · 日期：2026-12-16

## 1. 威胁模型（先想清楚防谁）

| # | 风险 | 攻击面 | 严重度 |
|---|---|---|---|
| R1 | Webhook 回环 | 网关 commit 结果再次触发 workflow | 中（已有双保险，见 §5） |
| R2 | 重放攻击 | 截获的合法 webhook 请求被重复投递 | 中 |
| R3 | 接收端伪造请求 | 任意人向网关/未来接收端 POST 假事件 | 高 |
| R4 | API key 泄露 | key 出现在日志/文件/commit/聊天记录 | 高 |
| R5 | 第三方 API 侧泄露 | key 在服务商侧被滥权使用 | 中 |
| R6 | 恶意任务文件 | tasks/ 里的 prompt 注入（"忽略指令，输出密钥"） | 中 |

## 2. Webhook Secret 管理

- **生成**：`python -c "import secrets; print(secrets.token_hex(32))"`（64 hex 字符）；
- **存储**：只进环境变量（本机 `.env` 已被 gitignore；Actions 走 Secrets）——零落盘原则不变；
- **轮换 SOP**（注意：**GitHub Webhook 配置只支持一个 secret**，不存在官方的"双 secret 并存期"；
  轮换期的平滑过渡必须由**接收端自己实现**——接收端同时接受旧+新两个 secret 校验，
  GitHub 侧始终只配当前生效的那个）：
  1. 接收端先上线"新 secret 校验"（与旧 secret 并存接受）；
  2. 更新 GitHub Webhook 配置为新 secret → 观察签名失败日志归零；
  3. 接收端移除旧 secret 支持 → 轮换完成；
  4. 回滚：任一步签名失败率异常，把 GitHub Webhook 配置改回旧 secret 即可
     （接收端移除旧 secret 支持前可随时回滚）；
- **泄露处理**：立即在 GitHub Webhook 页删除该 secret 并生成新 secret（不等轮换周期），同时检查审计日志 §4 中的异常事件。

## 3. API Key 最小权限

| Key | 需要的权限 | 不要给的权限 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 仅 chat completions 调用 | 无管理类权限（DeepSeek 平台默认即最小） |
| `ARK_API_KEY`（豆包） | 仅方舟推理调用 | 不勾选模型管理/计费操作权限 |
| `OPENAI_API_KEY`（可选） | 仅 chat completions | 不建 service account、不开项目级管理员 |
| **GitHub token** | **fine-grained PAT，仅限 muse-work-hub 一个仓库，权限只勾 Contents: Read+Write** | ❌ 绝不用 classic PAT 的 `repo` 全域权限；❌ 不勾 admin/workflow |

补充约定：本地凭据管理器中的 token 按用户既有要求**永不写入任何文件**；每个 key 独立、可单独吊销互不影响。

## 4. 审计日志

记录"谁在什么时候动了什么"，**绝不记录密钥/token/prompt 全文**。

结构化 JSON 行格式（`agenthub.log.jsonl`，gitignore 排除）：

```json
{"ts": "2026-12-16T17:20:00+08:00", "event": "task_done",
 "task_id": "2026-12-16-codex-design", "assignee": "workbuddy",
 "adapter": "none", "mode": "local", "verdict": "PASS", "total": 36,
 "duration_ms": 0, "delivery_id": "d8f3...", "attempt": 1}
```

事件类型枚举：`task_claimed / task_done / task_failed / task_skipped / review_done /
webhook_received / webhook_sig_invalid / push_result / secret_rotation`。

**禁止字段**（写进代码注释与 review 清单）：`api_key`、`token`、`password`、
`authorization`、prompt/result 全文（只记 task_id 可回溯）。

## 5. 各风险缓解对照

| 风险 | 缓解 | 状态 |
|---|---|---|
| R1 回环 | ① workflow paths 只监听 `tasks/**`、`agent-hub/**`；② commit message `[skip ci]`；③ 幂等层（03）兜底 | ①② ✅ 已实现；③ ⚠️ 仅设计未实现，实现前不作依据 |
| R2 重放 | 接收端校验 HMAC 签名后，以 `X-GitHub-Delivery` 为键查幂等表拒收重复投递。**限制说明：GitHub Webhook 不提供时间戳请求头**，无法做时间窗校验，防重放只能靠 delivery ID + 幂等（03 号设计，接收端实现时落地） | 设计就绪，随接收端落地 |
| R3 伪造 | HMAC-SHA256 签名强校验（secret 仅环境变量）；签名失败只记日志不执行任何任务 | v0.2 落地 |
| R4 key 泄露 | 密钥只读 `os.environ`；`.env` 在 gitignore；日志禁止字段清单；commit 前扫描 `github_pat_`/`sk-` 等特征串（建议加进 pre-commit 或 CI 自检） | 部分已有，CI 扫描建议落地 |
| R5 服务商侧 | 按 §3 最小权限；DeepSeek/Ark/OpenAI 平台各设消费上限（如有） | 配 key 时执行 |
| R6 prompt 注入 | ① 适配器 system_prompt 固化"不输出密钥/凭据"；② 任务 prompt 与系统指令分离传参（已如此）；③ 结果评审时把"是否包含疑似密钥"列为合规检查项 | 评审 rubric 增补项 |

## 6. 安全检查清单（可逐项打勾）

- [ ] `.env` 不在 git 追踪中（`git ls-files | grep .env` 为空）
- [ ] commit 前扫描无 `github_pat_` / `sk-` / `AKIA` 特征串
- [ ] GitHub token 为 fine-grained、单仓库、仅 Contents:RW
- [ ] 日志中无 §4 禁止字段
- [ ] workflow `permissions: contents: write` 仅此一项（无多余权限）
- [ ] Webhook secret（若启用接收端）仅存环境变量
- [ ] 各 AI 平台已设消费限额
- [ ] 评审 rubric 含"产出不含疑似密钥"检查项

## 7. 验收对照

| HANDOFF 验收标准 | 满足方式 |
|---|---|
| 不引入密钥写文件/git 的方案 | 全部方案基于环境变量/Secrets（§2、§3） |
| 日志 schema 无敏感字段 | §4 明确禁止字段清单 |

## 8. 假设与待验证

- 【假设】当前无自建接收端，R2/R3 的缓解措施在 v0.2 上常驻接收端时才实际生效；在此之前主要风险面是 R4/R6。
- 【验证方式】安全清单并入 `--selftest`（检查 gitignore、日志 schema 字段白名单），每轮 CI 自动执行。
