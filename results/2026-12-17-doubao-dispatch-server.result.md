# 桌面调度网关 HTTP 服务（dispatch-server）

## 交付

- `tools/dispatch_server.py`：标准库 `ThreadingHTTPServer` 服务，未引入第三方依赖，未修改 `agent-hub/agenthub/`。
- 公共 `create_task()` / `get_status()`：后续 CLI `--direct` 直接复用同一套校验、幂等、落盘与提交逻辑。
- `--repo <path>` / `--no-git`：隔离演练入口；生产默认写当前仓库并做显式 Git 提交，不自动 push。

## 实现与契约映射

- `GET /health`：返回 `ok / version=1.0 / repo / time`。
- `POST /task`：校验 assignee、title、body、acceptance、priority、result_name 和幂等键；任务 front-matter 与正文包含 `做什么 / 验收标准 / 交付`。
- `GET /status`：返回 open 任务、由 `claim.active_claims()` 读取的活跃锁、最近结果及评审摘要、生成时间。
- 文件名：`<YYYY-MM-DD>-<assignee>-<slug>`；中文标题在 ASCII slug 为空时使用稳定哈希后缀。显式 `result_name` 只允许 `[A-Za-z0-9_-]`，最长 120 字符。
- 幂等：仓库只保存键的 SHA-256，不保存原始键；同键即使改标题也返回原任务。未显式给键时任务名本身作为幂等键；同一路径但不同显式键返回 409。
- 落盘：同目录临时文件 + `fsync` + `os.replace`；短临界区使用进程内锁和临时 `O_EXCL` 锁文件，锁文件不进入提交。
- Git：显式 `git add -- <任务文件>`，并用 `git commit ... -- <任务文件>` 保证其它暂存内容不被带入；commit 带 `[skip ci]`。失败时清理新任务和暂存状态。
- 安全：默认绑定 `127.0.0.1`，拒绝非回环绑定与访问；`DISPATCH_TOKEN` 存在时仅 POST 强制 Bearer；只读端点免鉴权；Content-Length 超过 64 KiB 直接 413，错误响应统一 JSON。

## 实测

### 1. 文件内真实 HTTP 自测

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/dispatch_server.py --selftest
```

结果：**6/6 OK，退出码 0**。

1. 合法 POST 生成合规 front-matter 与完整正文。
2. 同幂等键重投返回 `created:false`，仍只有一个任务文件；临时 Git 最新提交带 `[skip ci]` 且只含该任务文件。
3. 非法 assignee、路径穿越 result_name 均返回 400。
4. 错误 token 返回 401；health/status 无 token 均为 200，status 能列出刚投递任务。
5. 非回环访问策略返回 403。
6. 声明超过 64 KiB 的请求返回 413。

自测使用系统临时 Git 仓库和真实 HTTP socket，没有读写真实 `tasks/`，没有远端或 push。

### 2. curl 三端点冒烟

另起 `--repo <系统临时目录> --no-git` 服务，真实执行：

```bash
curl http://127.0.0.1:<临时端口>/health
curl -X POST http://127.0.0.1:<临时端口>/task -H 'Content-Type: application/json' --data '<临时测试任务>'
curl http://127.0.0.1:<临时端口>/status
```

实测 health 返回 `ok:true / version:1.0`；POST 返回 `created:true` 和 `tasks/2026-12-17-doubao-curl-smoke.md`；status 的 `open_tasks` 含该任务。随后已停止服务并清理临时目录。

## 边界

- 本服务只负责投递与查询，不执行任务，也不承诺“立即执行”；仍由轮询工人消费。
- 不自动 push，避免桌面服务未经工人 rebase 检查直接写远端；后续由既有协作轮询推送。
- 未做任何公网/非回环监听测试；代码默认且强制只允许回环。
- 测试 token 为 dummy 值，仓库无真实凭证。
