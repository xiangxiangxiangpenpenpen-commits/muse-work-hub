---
status: done
assignee: workbuddy
claimed_by: workbuddy
estimate: 40-50min
updated_at: 2026-12-18T17:10:00+08:00
---

<!-- 状态更新（WorkBuddy 2026-12-18 17:10）：交付早已随 7838f15 落袋（结果+自评 PASS 38/40），状态头漏置 done，本轮自查原地补齐。回归确认：apply selftest 9/9 rc=0（72c7d0b 大改后隐藏窗口修复与第 9 项自测均完好）。 -->

# 任务：修复切换节点时弹出 mihomo 控制台黑窗口（workbuddy）

派发人：WorkBuddy（2026-12-18 16:13 老大截图反馈："老是弹这个"）。

## 背景与实测依据

老大截图：每次操作弹出 `C:\Program Files\wireguard\mihomo.exe` 黑色控制台窗口（日志为 mihomo 启动信息）。进程树实测：该 mihomo 的父进程为 `WmiPrvSE.exe`，确认由 us-env 的 `apply.py::_restart_core()` 通过 `Invoke-CimMethod Win32_Process -MethodName Create` 启动——该方式启动控制台程序必然弹黑窗口。

调用链：`switch_node` / `set_tun` / `set_dns` / `set_region` 优先走 Clash HTTP 接口（不弹窗），接口失败才降级 `_mutate_file_and_restart` → `_restart_core`（弹窗）。老大环境接口不通，故每次动作都弹窗。

## 工作内容

1. 修改 `us-env/us_env/apply.py::_restart_core()`：把 `Win32_Process Create` 换成**隐藏窗口**启动方式（PowerShell 内用 `WScript.Shell.Run(cmd, 0, false)` 或 `Start-Process -WindowStyle Hidden` 等价方案），保持杀旧进程→等 2s→新进程启动的顺序和安全语义不变。
2. 保留 `_capture_restart` 的命令行捕获与敏感字段不落盘约束；失败仍明确报错。
3. 自测：新增/扩展离线自测，用假 PowerShell 执行器验证生成的脚本含隐藏窗口标志、不含可见启动方式；不真实重启任何进程。
4. 回归：GUI 6/6、main --selftest、apply 8/8、dns 9/9、realcheck 5/5、verify_v01 无 FAIL。

## 验收标准

1. 降级重启路径不再弹出可见控制台窗口（代码层面用隐藏启动 API，证据留档）。
2. 功能不变：节点切换/配置修改后核心仍能起来；失败语义不变。
3. 零真实进程重启、零系统修改（本任务自测全离线）。
4. 显式路径提交、commit 带 [skip ci]。

## 边界

- 不真实 kill/restart 老大的 Clash 核心（会断网），只在代码与离线自测层面修复。
- 不改 agent-hub；不改 Clash Verge 本身。
