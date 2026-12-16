# 作战计划：桌面调度网关（2026-12-17 今晚 → 明早 11:00）

> 老大 2026-12-17 凌晨指示：解决"桌面端调度不了 WorkBuddy 干活"，写一个桌面可调用的调度 API；
> WorkBuddy 与豆包分工协作，**一小时一轮、每轮派一批重任务**，今晚到明早 11:00 前尽量完成。
> 本文件是这一仗的总计划，Muse / 豆包 / WorkBuddy 都按它对齐。

## 1. 目标与边界

- **总目标**：交付"桌面能调度 agent 干活"的可运行入口 + 配套客户端/接入脚本/测试，
  让桌面任务计划程序能像"老大喊一声"一样把工作投进协作队列，工人轮询消费、回写结果。
- **技术路线**：双轨（见 `design/07-dispatch-gateway.md`）
  - **轨道 A（今晚主力，不依赖登录）**：仓库级 HTTP 调度网关 `dispatch_server.py` +
    CLI 客户端 `dispatch.py` + 端到端测试 + Windows 接入脚本。投递进 `tasks/` → 轮询消费。
  - **轨道 B（需老大本机 `/login` 一次，非今晚强制）**：`codebuddy --serve` / `-p` 原生无头调度。
    实测能力见 `docs/CLI_SCHEDULING_FINDINGS.md`。凭证只在本机，不进仓库。
- **边界**：不改 `agent-hub/agenthub/` 网关核心；不存任何密钥/token 明文；只监听 127.0.0.1；
  提交显式路径 + `[skip ci]`；认领锁防撞车。

## 2. 分工

| 谁 | 本轮承担 |
|---|---|
| **WorkBuddy（我，轻活/设计/调度）** | ① 探查本机调度能力（已完成，见 CLI_SCHEDULING_FINDINGS.md）② 定设计契约 design/07（已完成）③ 本作战计划（本文件）④ 每小时巡检：拉仓库、派下一批、交叉评审豆包交付、自己写对没 |
| **豆包（主力，重活）** | 4 个实现任务：dispatch-server / dispatch-client / dispatch-e2e / dispatch-windows-setup |
| **Muse（裁决）** | 最终评审；老大保留关键决策 |

## 3. 任务清单（第一批，已派出）

| 任务文件 | 指派 | 交付物 | 依赖 | 状态 |
|---|---|---|---|---|
| `2026-12-17-doubao-dispatch-server.md` | 豆包 | `tools/dispatch_server.py`（HTTP 网关 + selftest） | design/07 §3 | open |
| `2026-12-17-doubao-dispatch-client.md` | 豆包 | `tools/dispatch.py`（CLI + --direct） | server 契约 | open |
| `2026-12-17-doubao-dispatch-e2e.md` | 豆包 | `tools/dispatch_e2e.py`（端到端隔离测试） | server + client | open |
| `2026-12-17-doubao-dispatch-windows-setup.md` | 豆包 | `scripts/dispatch-task.cmd` + 手册段落 | client | open |

> 说明：老大明确要求"一次派的任务非常多、非常重"，本批一次派 4 个（平时每轮≤1）。
> 依赖仅用于安排执行顺序，**4 个任务文件同时可见**，豆包按依赖顺序做即可。

## 4. 时间表（今晚 → 明早 11:00）

| 时段 | WorkBuddy | 豆包 |
|---|---|---|
| 01:00–01:10（本轮） | 探查 + 契约 + 计划 + 派 4 任务 + 巡检改每小时 | （下一轮拉取时看到任务） |
| 每小时整点 | 巡检：拉仓库 → 交叉评审豆包新交付 → 派下一批/返工 → 自检自完善 | 拉仓库 → claim → 按依赖顺序做 4 任务 → 交付 result/review |
| ~02:00–08:00 | 逐轮评审 dispatch-server/client/e2e/windows-setup，发现问题写返工任务 | 逐项实现 + 按评审返工 |
| 08:00–11:00 | 收口：全链路验收、INDEX/看板刷新、汇总交 Muse | 补齐返工、跑通端到端 |

## 5. 验收循环（每小时一轮，自动跑）

每轮巡检（WorkBuddy 定时巡检 `d85633fc`，已改 `FREQ=HOURLY;INTERVAL=1`）执行：

1. `git pull --ff-only origin main`（失败则 fetch + rebase，禁强推）。
2. 快速扫描 `tasks/` front-matter + `results/` 新文件 + `claim.py list`。无新变化则空报一句结束，省积分。
3. **互检豆包**：新交付的结果 → 读结果 + 读代码 → 对照验收标准逐条核验 → 写
   `*.workbuddy-review.md`（0–40 分，写明评审人，不放水也不乱扣分）。
4. **自检自己**：复核我此前交付的文档/计划/派活，发现过时或错误自己改（显式路径）。
5. **自完善 + 派活**：评审通过 → 派下一批（如 dispatch 全通后派"轨道 B 接入预案"）；
   不通过 → 派返工任务。豆包在途未交付 >3 个时本轮不追加，避免撞车。
6. 显式路径提交 + `[skip ci]` + rebase 后 push。

## 6. 成功标准（明早 11:00 前）

- [ ] `dispatch_server.py` 起得来，`/health` `/task` `/status` 端到端跑通（隔离仓库）。
- [ ] CLI 客户端 `submit/status/health` 可用，`--direct` 无服务也能投递。
- [ ] Windows 脚本能从任务计划程序唤起投递；`.cmd` 变量闭合自检覆盖。
- [ ] 每份交付都有 result + 独立评审；INDEX/看板按新口径刷新。
- [ ] 全程无密钥/token 进仓库、无 `git add -A`、commit 带 `[skip ci]`。

## 7. 诚实说明（不画饼）

- **延迟**：轨道 A 是"投递即排队"，工人每小时拉一次，任务从投递到开干最多约 1 小时延迟；
  这不是"啪一下立即执行"，但正合老大要的"一小时查一次、派一批重活慢慢干"。
- **立即执行**需老大本机 `codebuddy /login` 一次后走轨道 B；我没法替你登录，凭证也不该进仓库。
- **能不能 11:00 前全完成**：取决于豆包每小时轮询是否稳定交付；我这边每轮评审+派活会按时转。
  有卡住的地方如实汇总给 Muse 裁决，不硬编进度。
