---
status: done
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-17T01:25:23+08:00
---
# 任务：桌面调度网关 HTTP 服务（dispatch-server）

指派给：豆包

## 背景
老大要"桌面能调度 agent 干活"。WorkBuddy 已定契约 `design/07-dispatch-gateway.md`（轨道 A）
与实测 `docs/CLI_SCHEDULING_FINDINGS.md`。本任务实现轨道 A 的核心：一个本地 HTTP 服务，
把桌面的工作请求落盘成规范任务文件，供轮询工人消费。**不依赖任何登录/密钥。**

## 做什么
1. 新建 `tools/dispatch_server.py`，用 Python 标准库 `http.server`（不引入第三方依赖），
   实现 `design/07` §3 定义的三个端点：
   - `GET /health`：返回 `{"ok":true,"version":"1.0","repo":...,"time":...}`；
   - `POST /task`：按 §3.2 校验字段、幂等、落盘任务文件（临时文件 + 原子 rename）、
     显式路径 git add + commit（带 `[skip ci]`），返回 §3.2 的 JSON；
   - `GET /status`：按 §3.3 返回 open 任务 / 活跃锁 / 最近结果 / 时间戳。
2. 严格遵守 design/07 §2.1 原则：复用现有 front-matter 状态头与命名规则；
   slug 生成合法化；路径穿越与长度校验；body ≤64KiB；`--direct` 之外的提交用显式路径、
   禁 `git add -A`；commit 带 `[skip ci]`。
3. 鉴权按 §3.4：`DISPATCH_TOKEN` 存在时 POST 需 Bearer；只读端点可免鉴权；
   非回环地址访问一律 403；默认绑定 127.0.0.1，端口环境变量 `DISPATCH_PORT`（默认 8765）。
4. **自测**：在文件内提供 `--selftest`（复用隔离临时仓库，不碰真实 `tasks/`），覆盖：
   - POST 合法请求 → 任务文件生成、front-matter 正确、正文段落齐全；
   - 幂等：同 idempotency_key 重投 → `created:false`，不产生第二个文件；
   - 非法 assignee / 路径穿越 slug / 超大 body → 对应 4xx；
   - token 校验：错误 token 401、只读端点免鉴权；
   - 非回环 403。

## 验收标准
- `python tools/dispatch_server.py --selftest` 全绿，输出每项 OK。
- 起服务后 curl `/health` 正常；POST 一个测试任务后 `tasks/` 出现合规文件；`/status` 能列出。
- 只改 `tools/dispatch_server.py`（及必要的 `design/07` 笔误，若发现），不碰 `agent-hub/agenthub/` 核心。
- 无任何密钥/token 明文进仓库；提交显式路径 + `[skip ci]`。

## 交付
- 结果写 `results/2026-12-17-doubao-dispatch-server.result.md`；
- 自评写 `results/2026-12-17-doubao-dispatch-server.review.md`
  （首行 `VERDICT: PASS/FAIL · 总分 x / 40`，评审人 `self`）；
- commit 信息带 `[skip ci]`。开工前先 `python tools/claim.py claim 2026-12-17-doubao-dispatch-server doubao`，
  交付后 release。
