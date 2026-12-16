# 桌面调度端到端演练（dispatch-e2e）

## 交付

- `tools/dispatch_e2e.py`：直接运行或 `--selftest` 均可；每步输出 OK，全过退出 0，任一断言失败或真实仓库发生变化退出 1。
- 使用真实 `dispatch_server.make_server()`、真实 `tools/dispatch.py` 子进程、真实 `tools/claim.py` 子进程，没有另写假 server/client。
- 本次未修改 `tools/dispatch_server.py` 或 `tools/dispatch.py`；全链路未发现需要返工的接口问题。

## 实测

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/dispatch_e2e.py
```

结果：**11/11 OK，退出码 0，全程无 push**。

1. 真实 CLI `health` 返回服务在线、版本 1.0。
2. 真实 CLI `submit` 经 HTTP 投递，任务原子落盘；front-matter 和 `做什么 / 验收标准 / 交付` 完整。
3. `/status` 初始 `open_tasks` 含该任务，`in_progress` 为空。
4. 同参数与幂等键重投，CLI 显示幂等，任务文件仍只有一个。
5. 原始 HTTP 投放 `assignee=root` 返回 400。
6. 真实 `claim.py claim` 后，按工人约定同步临时 front-matter；`/status` 从 open 转为 in_progress，worker 为 doubao。
7. workbuddy 再 claim 同一任务返回非零，提示已被 doubao 认领；原锁未被覆盖。
8. 写入桩 result/review、状态转 done、真实 release 后，open 和活跃锁均为空，`recent_results` 显示该结果 `PASS 40/40`。
9. 真实 CLI `status` 最终输出包含结果、PASS 和“活跃认领（0）”。
10. 临时目录退出后，测试任务、锁、结果全部清理。
11. 真实仓库前后 **172 个文件项**逐文件 SHA-256 一致，HEAD 一致。

## 隔离与真实性

- 临时仓库只有测试 `tasks/`、`results/`；server 使用 `--no-git` 对应的 `use_git=False`，无远端、无 commit、无 push。
- token 是 dummy 测试值，仅存在于临时进程环境；没有真实密钥。
- 工人状态迁移发生在临时任务上，与现有“claim 后更新 front-matter、完成后 done + release”约定一致。
- 结果和评分是专门为状态解析写的桩数据，仅用于临时测试，没有被当成真实任务成果交付。

## 结论

design/07 轨道 A 的“桌面投递 → 任务落盘 → 工人认领 → 结果回写 → 状态查询”已用实际接口跑通。它证明的是投递后轮询消费的链路，不代表立即执行或真实模型执行。
