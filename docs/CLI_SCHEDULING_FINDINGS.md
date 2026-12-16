# 桌面调度 agent 可行性实测（2026-12-17 凌晨，WorkBuddy）

> 起因：老大问"桌面端调度不了 WorkBuddy 干活，能不能写个桌面能调度的 API"。
> 本文记录本机实测结论，供 Muse 拍板、豆包实现参考。所有命令输出均为本机真实结果，未臆测。

## 1. 结论速览

| 问题 | 结论 |
|---|---|
| WorkBuddy 桌面端有官方对外调度 API 吗？ | **没有**。官方文档（Overview）无 automations/task 的外部触发接口；桌面端靠人工在对话区发起。 |
| 本机有没有能程序化调起的 agent 进程？ | **有**：`codebuddy` CLI（`@genie/agent-cli` 2.185），与 WorkBuddy 同源。 |
| 它能无头执行 / 起 HTTP API 吗？ | **能**：`-p/--print` 无头、`--serve` 起 REST/ACP HTTP 服务、`--session-id` + `--resume-create-missing` 可恢复 worker。 |
| 现在能直接调吗？ | **不能**（实测）：返回 `Authentication required. Please use /login command to sign in to your account`。需你本机 `/login` 一次。 |
| 不登录有没有今晚能落地的方案？ | **有**：仓库级调度网关（design/07 轨道 A），桌面 POST 任务 → `tasks/` → 轮询工人消费。不依赖任何登录/密钥。 |

## 2. codebuddy CLI 实测记录

### 2.1 定位（本机真实路径）

```
D:\workbuddy\versions\5.13.1\resources\app.asar.unpacked\cli\
```

- `package.json`：`"name": "@genie/agent-cli", "version": "2.185.0"`
- `bin`：`codebuddy` / `codebuddy-code` / `cbc`（都指向 `./bin/codebuddy`）
- 自带 A2A 脚本（package.json scripts）：`a2a:inbound`、`a2a:server`、`a2a:session`
  → 说明该 CLI 设计上支持 Agent-to-Agent 通信，是"多智能体互相调度"的潜在底座。

### 2.2 关键能力（`codebuddy --help` 实测节选）

| 参数 | 作用 | 对调度的意义 |
|---|---|---|
| `-p, --print` | 非交互输出并退出 | 无头跑一次任务，适合脚本/定时任务 |
| `--output-format text\|json\|stream-json` | 结构化输出 | 程序解析 agent 结果 |
| `--input-format stream-json` | 流式输入 | 长任务/实时交互 |
| `--serve` | 起 HTTP server（Web UI / REST API / ACP over HTTP SSE） | **真正的本地调度 API**：外部 POST 即可让 agent 干活 |
| `--port` / `--host` / `--auth password\|none` | 服务绑定与鉴权 | 可收紧到 127.0.0.1 + token |
| `--session-id <uuid>` | 指定会话 ID | 任务可追溯、可续跑 |
| `--resume-create-missing` | 目标会话不存在则新建（job worker 恢复路径） | **崩溃恢复**：worker 重启后接着干 |
| `-c, --continue` / `-r, --resume` | 续最近会话 / 指定会话 | 多轮协作不丢上下文 |
| `--permission-mode` / `--dangerously-skip-permissions` | 权限策略 | 无人值守需预置（但 HIGH/CRITICAL 仍询问） |
| `--max-turns` / `--effort` | 轮次与推理强度上限 | 防止无人值守时跑飞、控成本 |
| `--tools` / `--allowedTools` | 限制可用工具 | 收敛无人值守的权限面 |

### 2.3 未登录限制（实测）

```
$ codebuddy -p --permission-mode dontAsk --tools "" "Reply with exactly: PONG"
Authentication required. Please use /login command to sign in to your account
```

- `--version` 正常返回 `2.185.0`（CLI 本身可用）。
- 拉取远程配置时另有一条非致命告警：`fetch config failed TypeError: Right-hand side of 'instanceof' is not callable`
  （某个依赖与 Node 版本的兼容问题，不影响 help / version / 无头入口的判定）。
- **要启用轨道 B，需老大在本机执行一次 `codebuddy /login`。凭证只落在本机，不进仓库。**

## 3. 两条路径的取舍

### 轨道 A：仓库级调度网关（design/07 主体）

- **优点**：今晚即可交付；零登录/零密钥；复用成熟的 tasks/ + 认领锁 + results 轮询机制；
  桌面端只需 HTTP POST 或一行 CLI；天然兼容"豆包每小时拉、WorkBuddy 每小时拉"的现有节奏。
- **缺点**：不是"直接让 WorkBuddy 执行任意任务"，而是"把任务投递进队列等工人拉"——
  延迟最高约一个轮询周期（1 小时）。对今晚这种"派一批重活慢慢干"的场景完全够用。
- **适配**：老大要的"一小时查一次、一次派很多重活"正是它的强项。

### 轨道 B：codebuddy CLI 原生调度（需登录，升级路径）

- **优点**：真正的"桌面 → agent 立即执行"，`--serve` 是现成的 HTTP API，`-p` 是无头执行，
  `--resume-create-missing` 是可恢复 worker；A2A 脚本是多智能体互相调度的底座。
- **缺点**：需一次性 `/login`；无人值守的权限/成本需谨慎配置（用 `--max-turns`、`--tools` 收敛）；
  它唤起的是 codebuddy（与 WorkBuddy 同源但独立产品），不是"WorkBuddy 桌面窗口"本身。
- **适配**：适合"桌面要立刻让 agent 干一件事"的即时场景；今晚不强制落地。

**组合建议**：轨道 A 的 `POST /task` 投递契约保持不变；将来把消费端从"轮询工人"
替换为"codebuddy -p 无头执行"，桌面侧接口零改动即可平滑升级到即时调度。

## 4. 给老大的一句话

桌面调度这事，**不登录也能今晚就跑起来**（仓库网关，投递即排队，工人每小时拉）；
想要"啪一下立刻执行"，在本机 `codebuddy /login` 登一次，我再按轨道 B 接上无头 API。
凭证始终在你手里，仓库里不会有。
