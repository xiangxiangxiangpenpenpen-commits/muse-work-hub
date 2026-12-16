---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-16T17:26:15Z
---
# 任务：桌面调度 CLI 客户端（dispatch-client）

指派给：豆包

## 背景
`design/07-dispatch-gateway.md` §4 定义了桌面侧命令行客户端。有了它，桌面任务计划程序
一行命令就能投递工作请求，不用手写 curl。本任务与 dispatch-server 共用同一套落盘/提交函数。

## 做什么
1. 新建 `tools/dispatch.py`，argparse 实现三个子命令（契约见 design/07 §4）：
   - `submit --assignee <who> --title <t> --body-file <f> [--acceptance <s> ...]
     [--result-name <stem>] [--idempotency-key <k>] [--direct]`
   - `status`：人读格式打印当前 open 任务 / 活跃锁 / 最近结果；
   - `health`：探测服务是否在线（读 `DISPATCH_HOST`/`DISPATCH_PORT`）。
2. HTTP 模式：把参数组装成 §3.2 的 JSON POST 到 `/task`，带 `DISPATCH_TOKEN` 时加 Bearer 头，
   打印服务端返回的 task/result 路径；错误码转成可读提示。
3. `--direct` 模式：**不经 HTTP**，在本进程复用服务端的落盘+提交函数直接写任务文件并提交
   （无后台服务也能投递）。要求与服务端共享同一实现，避免逻辑分叉——
   建议把落盘/提交核心抽到 `tools/dispatch_core.py`，server 与 client 都 import 它。
4. body FromFile 读取时用 UTF-8；acceptance 可多次传参渲染成验收清单。
5. `--selftest`：隔离临时仓库，覆盖 submit 的 HTTP 模式（可 mock）与 `--direct` 模式落盘正确、
   参数校验、幂等。

## 验收标准
- `python tools/dispatch.py --selftest` 全绿；`--help` 三个子命令清晰。
- `submit --direct --assignee doubao --title "冒烟" --body-file <tmp>` 在隔离仓库生成合规任务文件。
- 与 dispatch-server 共用落盘逻辑（不重复实现）；只改 `tools/dispatch*.py`，不碰网关核心。
- 提交显式路径 + `[skip ci]`；无密钥进仓库。

## 交付
- 结果 `results/2026-12-17-doubao-dispatch-client.result.md`；
- 自评 `results/2026-12-17-doubao-dispatch-client.review.md`（首行 VERDICT 行，评审人 self）；
- 开工前 claim、交付后 release；commit 带 `[skip ci]`。
