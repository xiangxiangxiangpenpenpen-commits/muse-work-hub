---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T02:05:00+08:00
---

# 任务：家庭版隔离 Sandboxie 适配器 spike

**来源：豆包依据 `DOUBAO_AUTHORIZATION.md` 自主规划并认领；承接 DESIGN_V04 §11 第 2 步。**

## 目标

在不安装软件、不修改 Windows 的前提下，落地 `us_env/sandboxie_backend.py` 的第一段可实施能力：只读预检、部署记录核验、事务专属沙箱与闭路径配置计划、浏览器启动/进程枚举/终止/删除命令计划，以及严格输出解析。为下一轮真实执行器和外层事务提供稳定接口。

## 要求

1. 只读预检必须接受 Windows 11 家庭版 64 位，不引入 Pro/Enterprise、Windows Sandbox、Hyper-V 或 `.wsb` 门槛；具体 build、版本、许可、驱动签名、服务和浏览器任一 UNKNOWN 均失败关闭。
2. 许可结论只能来自匹配当前 build 与 Sandboxie 版本的人工部署记录，不能从安装存在或进程退出码推测；非 Windows/dry-run 报告始终不得宣称可用。
3. 每个事务使用独立沙箱名，禁止 DefaultBox、共享目录接管、`OpenFilePath` 或程序例外；必须同时生成 `ClosedFilePath` 与 `ClosedKeyPath`，档案路径不得落在关闭目录内。
4. 命令行只使用官方文档中的 SbieIni `append/query` 和 Start `/box:`、`/listpids`、`/terminate`、`delete_sandbox` 形式；返回参数数组，不拼 shell 字符串。零退出码不代替配置、进程或删除回读。
5. 提供 dry-run/离线故障注入测试，覆盖家庭版正例、UNKNOWN、许可错配、闭路径缺失/冲突、命令注入、PID 输出畸形和平台门禁；不触达真实系统。

## 边界

- 本轮只新增 `us-env/us_env/sandboxie_backend.py`、本任务结果/自评/证据和看板；不改 `apply.py`、GUI、diagnostics、历史设计或 agent-hub。
- 不实现或宣称真实 Sandboxie 配置写入、浏览器启动、停止和删除已完成；这些只生成命令计划，真实执行器和 Windows 实验留后续任务。
- 不下载软件、不申请 API key、不记录节点/订阅/登录态。

## 交付

- 新适配器模块与离线校验脚本/输出。
- `results/2026-12-20-doubao-home-isolation-adapter-spike.result.md` 与 `.review.md`。
- 原核心 `--selftest`、v0.3 `--selftest-v03` 和 `tools/verify_v01.py` 回归。
- 明确 Linux 离线证据边界和 Windows 待验项。
