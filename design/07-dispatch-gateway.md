# 设计 07：桌面调度网关（Dispatch Gateway）

> 状态：契约定稿（2026-12-17 凌晨，WorkBuddy）。本文件是任务
> `2026-12-17-doubao-dispatch-gateway` / `-client` / `-e2e` / `-windows-setup` 的实现依据。
> 目标：解决"桌面端没法主动调度 agent 干活"的死结——提供一个桌面可调用的入口，
> 把工作请求投递进协作仓库，由轮询的工人（豆包 / WorkBuddy）消费并回写结果。

---

## 1. 背景与能力探查结论（实测，不画饼）

老大提出"桌面端调度不了 WorkBuddy 自己干活，能不能写个桌面能调度的 API"。
WorkBuddy 本体在 2026-12-17 凌晨对本机做了实测，结论如下（详见 `docs/CLI_SCHEDULING_FINDINGS.md`）：

| 候选路径 | 实测结果 | 结论 |
|---|---|---|
| WorkBuddy 桌面端官方对外 API | 官方文档无 automations / task 的外部触发接口 | **不存在**，无法直接用 |
| 本机 `codebuddy` CLI（`@genie/agent-cli` 2.185） | 存在，支持 `-p` 无头 / `--serve` HTTP API / `--session-id` / `--resume-create-missing` / a2a 脚本 | **有能力**，但 `/login` 未登录，直接调用返回 `Authentication required` |
| 仓库轮询（现有机制） | 豆包每小时拉、WorkBuddy 每小时拉（本次改回），认领锁 + results 去重成熟 | **可靠、不依赖登录** |

**决策：双轨并行。**

- **轨道 A（本设计主体，今晚可交付、不依赖任何登录/密钥）**：仓库级 HTTP 调度网关。
  桌面端（Windows 任务计划程序 / 手工 curl / 任意脚本）向本地 HTTP 服务 POST 一个工作请求，
  服务把它写成规范的任务文件落入 `tasks/`，轮询工人自动认领、执行、回写 `results/`。
  网关再提供 `GET /status` 让桌面端查询任务进展。本质是**把"老大喊一声"变成可编程的入口**。
- **轨道 B（升级路径，需你登录一次）**：登录 `codebuddy` 后，用 `codebuddy --serve` 或
  `codebuddy -p "<prompt>"` 直接唤起无头 agent，实现真正的"桌面 → agent 执行"。
  本设计只定义接口契约与衔接点，不强制今晚落地（登录凭证不进仓库）。

---

## 2. 轨道 A 架构

```
 ┌─────────────────────┐        HTTP (127.0.0.1:8765)
 │ 桌面任务计划程序      │  ──POST /task──▶  ┌──────────────────────┐
 │ / 手工 curl          │  ◀──GET /status── │ dispatch_server.py   │
 │ / submit-task.cmd   │                   │ (标准库 http.server)  │
 └─────────────────────┘                   └──────────┬───────────┘
                                                      │ 写任务文件（原子）
                                                      ▼
                                            ┌──────────────────────┐
                                            │ tasks/<ts>-<who>-    │
                                            │       <slug>.md      │
                                            │ (front-matter 状态头) │
                                            └──────────┬───────────┘
                                                       │ git commit+push
                                                       ▼
                                            GitHub origin/main
                                                       │ 轮询拉取（每小时）
                                       ┌────────────────┴────────────────┐
                                       ▼                                 ▼
                               豆包（重活）                      WorkBuddy（轻活/评审）
                                       │ claim → 完成 → result/review      │
                                       └────────────────┬────────────────┘
                                                        ▼
                                              GET /status 可查进度
```

### 2.1 设计原则（对齐现有约定）

1. **不重复造轮子**：认领锁用 `tools/claim.py`，任务/结果格式、front-matter 状态头沿用现有约定
   （见 `docs/PLATFORM_GUIDE.md`）；网关只负责"投递"和"查询"，不负责执行。
2. **提交显式路径 + `[skip ci]`**：网关写文件后提交时必须显式 `git add <具体文件>`，
   禁用 `git add -A`；commit message 带 `[skip ci]`，避免 Actions 误消费。
3. **安全默认收紧**：只监听 `127.0.0.1`；可选 token 校验（环境变量 `DISPATCH_TOKEN`）；
   任务名/字段做路径穿越与长度校验；单次 POST body 限 64 KiB。
4. **幂等**：同一 `idempotency_key`（或任务名）重复投递不产生重复任务文件，返回既有状态。
5. **可测**：全部核心逻辑可在临时仓库做隔离单测/端到端测试，不碰真实 `tasks/`。

---

## 3. HTTP 接口契约（轨道 A）

服务默认 `http://127.0.0.1:8765`，可用 `DISPATCH_HOST` / `DISPATCH_PORT` 覆盖。

### 3.1 `GET /health`

健康检查，无需鉴权。

```json
{ "ok": true, "version": "1.0", "repo": "/abs/path/muse-work-hub", "time": "2026-12-17T01:00:00+08:00" }
```

### 3.2 `POST /task`

投递一个工作请求。请求体 JSON：

```json
{
  "assignee": "doubao",              // 必填：doubao | workbuddy（小写）
  "title": "实现 XX 模块",            // 必填：任务标题
  "body": "## 背景\n...\n## 做什么\n...", // 必填：任务正文（Markdown）
  "acceptance": ["跑通 selftest", "结果写 results/xxx.result.md"], // 选填：验收标准数组
  "result_name": "2026-12-17-doubao-xx", // 选填：任务/结果文件名 stem；缺省由服务端生成
  "idempotency_key": "abc123",       // 选填：幂等键；缺省用 result_name
  "priority": "normal"               // 选填：normal | high，仅影响文件名排序提示
}
```

成功响应 `201`：

```json
{
  "ok": true,
  "task": "tasks/2026-12-17-doubao-xx.md",
  "result": "results/2026-12-17-doubao-xx.result.md",
  "status": "open",
  "created": true        // false = 命中幂等，返回既有任务
}
```

错误响应：`400` 参数错误 / `401` token 无效 / `409` 文件名冲突 / `413` body 过大 / `500` 内部错误，
统一形如 `{ "ok": false, "error": "具体原因" }`。

**服务端落盘规则（强约束）**：

- 文件名 stem 规则：`<YYYY-MM-DD>-<assignee>-<slug>`，slug 由 title 生成（小写、连字符、去非法字符），
  若提供 `result_name` 则以它为准但必须校验合法字符 `[A-Za-z0-9_-]`。
- 文件头必须是 front-matter：
  ```
  ---
  status: open
  assignee: <assignee>
  claimed_by: ""
  updated_at: <ISO8601+08:00>
  ---
  ```
- 正文必须包含：`# 任务：<title>`、`指派给：<assignee>`、`## 做什么`、`## 验收标准`、`## 交付`
  （`## 验收标准` 由 `acceptance` 渲染；`## 交付` 写明结果/自评文件路径）。
- 写文件用**临时文件 + 原子 rename**，避免半截文件；提交用显式路径 + `[skip ci]`。

### 3.3 `GET /status`

返回协作看板的轻量视图（供桌面端/人查看进度），无需鉴权。

```json
{
  "ok": true,
  "open_tasks": [{"task": "...", "assignee": "...", "status": "open"}],
  "in_progress": [{"task": "...", "worker": "..."}],      // 来自 claim.py list
  "recent_results": [{"name": "...", "verdict": "PASS", "score": 37}],
  "generated_at": "2026-12-17T01:00:00+08:00"
}
```

### 3.4 鉴权

若设置环境变量 `DISPATCH_TOKEN`，则 `/task`（写操作）必须在
`Authorization: Bearer <token>` 头携带正确 token；`/health`、`/status` 只读可免鉴权。
未设置 `DISPATCH_TOKEN` 时仅允许本机回环地址访问（非回环直接 403）。

---

## 4. CLI 客户端（轨道 A）

`tools/dispatch.py`，让桌面任务计划程序一行命令投递，无需手写 curl：

```
python tools/dispatch.py submit --assignee doubao --title "实现 XX" \
    --body-file task.md --acceptance "跑通自检" --acceptance "写结果文件"

python tools/dispatch.py status           # 打印任务进展（人读格式）
python tools/dispatch.py health           # 探测服务是否在线
```

- 服务端未启动时，`submit` 支持 `--direct` 模式：不经 HTTP，直接在本进程写任务文件 + 提交
  （便于无后台服务的场景）。`--direct` 与 HTTP 共用同一套落盘/提交函数，避免逻辑分叉。

---

## 5. 桌面接入（Windows）

`scripts/dispatch-task.cmd`（豆包实现）：演示从 Windows 任务计划程序每小时唤起一次，
调用 `dispatch.py` 投递/查询。要求：

- ASCII 注释（避免 GBK 代码页乱码，沿用 `start-resident.cmd` 的教训）；
- 用绝对路径定位 python 与仓库（上次 `cd /d "%HUB_DIR"` 漏 `%` 的 typo 教训）——
  自检需覆盖 `.cmd` 关键命令与变量闭合（现有 selftest 用例 35 已具备 `%VAR%` 闭合检查）；
- 日志追加写 `agent-hub/data/logs/dispatch.log`（`data/` 已被忽略，不进 git）。

---

## 6. 轨道 B 衔接点（需登录，非今晚强制）

你在本机执行一次 `codebuddy /login`（凭证只在本机，不进仓库）。之后：

```
codebuddy --serve --host 127.0.0.1 --port 8787 --auth none   # 起 HTTP API
codebuddy -p --permission-mode dontAsk "<prompt>"            # 无头跑一次
codebuddy -p --resume-create-missing --session-id <id> ...   # 可恢复的 job worker
```

`docs/CLI_SCHEDULING_FINDINGS.md` 记录完整实测与取舍。本设计不要求把登录写进任何自动化，
凭证安全由你掌控。轨道 A 的 `POST /task` 契约可作为轨道 B 的上游：将来只需把"消费端"
从"轮询工人"替换成"codebuddy 无头执行"，投递侧（桌面）无需改动。

---

## 7. 非目标（明确不做）

- 不实现任务的具体执行（执行仍由豆包 / WorkBuddy 完成）。
- 不在仓库内存放任何登录凭证、API key、token 明文（token 只从环境变量读）。
- 不改动 `agent-hub/agenthub/` 网关核心实现（网关调度与本调度网关是两回事）。
- 不监听 `0.0.0.0`、不做公网暴露（安全默认；如要内网访问由 Muse 另行拍板）。
