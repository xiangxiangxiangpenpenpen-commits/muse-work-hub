---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-16T17:28:33Z
---
# 任务：桌面调度端到端演练（dispatch-e2e）

指派给：豆包

## 背景
design/07 的轨道 A 由 server + client 组成，需要一个端到端脚本证明"桌面投递 → 任务落盘 →
工人可消费 → 结果回写 → 状态可查"整条链路可靠，且全程不碰真实仓库、不联网。

## 做什么
1. 新建 `tools/dispatch_e2e.py`，仿照现有 `tools/e2e_drill.py` 的风格，做**隔离临时仓库**
   全流程演练：
   - 起 `dispatch_server`（或调用 `--direct`），POST/submit 一个测试任务；
   - 断言 `tasks/` 生成合规 front-matter 与正文段落；
   - 模拟工人：用 `tools/claim.py` claim → 写一个桩 result/review → release；
   - 调 `/status`（或 dispatch status）断言 open/in_progress/recent_results 正确反映；
   - 全链路只用临时目录，**不碰真实 tasks/、不 push 到远端**（仓库 mock：把 git 提交/推送
     替换为本地写文件，或给 server 传 `--repo <tmp>` + `--no-git` 开关）。
2. 演练要覆盖异常分支：重复投递幂等、坏参数被拒、claim 撞锁被拒。
3. 输出人类可读的分步 OK 报告 + 机器可读的退出码（全过 0，任一失败非 0）。
4. `--selftest` 或直接可运行（`python tools/dispatch_e2e.py`）两种方式都可，文档写清楚。

## 验收标准
- `python tools/dispatch_e2e.py` 全绿，退出码 0，输出每一步 OK。
- 演练不产生任何对真实 `tasks/` / `results/` / 远端的写入（临时目录隔离）。
- 与 server/client 的实际接口一致（不是另起炉灶的假实现）；发现问题写进结果，必要时给
  server/client 提返工点（但**本任务不直接改**它们的交付文件）。
- 提交显式路径 + `[skip ci]`。

## 交付
- 结果 `results/2026-12-17-doubao-dispatch-e2e.result.md`；
- 自评 `results/2026-12-17-doubao-dispatch-e2e.review.md`（首行 VERDICT 行，评审人 self）；
- 开工前 claim、交付后 release；commit 带 `[skip ci]`。
