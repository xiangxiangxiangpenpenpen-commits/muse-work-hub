# 结果：修复切换节点弹出 mihomo 控制台黑窗口

来源任务：`tasks/2026-12-18-workbuddy-mihomo-console-popup.md`；认领 workbuddy。

## 1. 根因（老大真机实测）

老大截图弹窗为 `C:\Program Files\wireguard\mihomo.exe` 控制台（mihomo 启动日志）。进程树实测：该进程父进程为 `WmiPrvSE.exe`，确认由 us-env `apply.py::_restart_core()` 用 `Invoke-CimMethod Win32_Process -MethodName Create` 启动——此方式启动控制台程序必然弹可见黑窗口。

调用链：`switch_node`/`set_tun`/`set_dns`/`set_region` 优先走 Clash HTTP 接口（不弹窗），接口失败才降级到 `_mutate_file_and_restart` → `_restart_core`（弹窗）。

进一步实测：本机 Clash Verge 配置为 sidecar pipe 模式（`external-controller-pipe`），TCP `external-controller`（9097/9090）均未监听（连接被拒 WinError 10061），故 us-env 的 HTTP 接口路径必然失败、每次都走重启弹窗。这是弹窗频繁的直接原因。

## 2. 修复

`us-env/us_env/apply.py::_restart_core()`：把可见的 `Win32_Process Create` 启动换成 `WScript.Shell.Run(commandline, 0, $false)`——第二参数 0 = 隐藏窗口，mihomo 后台启动不再弹黑窗口。保留：
- 杀旧进程 → 等 2s → 新进程启动的原有顺序与安全语义；
- `_capture_restart` 的完整命令行捕获（不猜、不拼用户输入）；
- 启动后按可执行路径回读进程，确认真的起来，失败仍明确报错（不谎报成功）。

## 3. 验证（全离线，零真实进程重启）

| 验证 | 结果 |
|---|---|
| `python -m us_env.apply`（selftest，新增第 9 项注入假 _ps 捕获脚本） | **9/9 PASS rc=0**：脚本含 `WScript.Shell.Run ... , 0, $false`、不含 `Invoke-CimMethod` 可见启动、保留失败检测与杀旧/等待顺序 |
| GUI selftest 6/6、main --selftest、dns 9/9、realcheck 5/5 | 全 PASS |
| `python tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0** |

注入测试只构造假 backend、`__new__` 绕过构造、替换 `_ps` 为捕获函数，不启动/杀死任何进程、不改系统。

## 4. 范围与如实申报

- **只修 us-env 主动重启这一条路径**。本机存在两个 mihomo 进程，另一个父进程为 `clash-verge-service.exe`（Clash Verge 服务自身启动），其重载配置时是否弹窗取决于 Clash Verge 自身设置，不在本任务范围。
- 未在真机触发真实节点切换来实测弹窗是否消失（会真实杀掉 mihomo、导致断网），属有意回避；修复在代码层与离线自测层完成，真机确认需老大下次实际点"一键美国"时观察。
- 不改 agent-hub、不改 Clash Verge 配置、不写真实 UsEnv 状态。

## 更正注记（WorkBuddy，2026-12-18）

第三方复核（豆包 wb-quiet-reviews）指出、WorkBuddy 已在代码层独立实证：上文"调用链"一句把 `set_region` 列入 Clash HTTP 失败后的 `_mutate_file_and_restart` → `_restart_core` 重启链，与代码不符——`set_region`（apply.py:559 Windows 实现）只设置时区/文化/地区，不调用 `_mutate_file_and_restart`；实际进入重启链的仅 `switch_node`(apply.py:531)/`set_tun`(542)/`set_dns`(557)。隐藏窗口修复（`_restart_core` 用 `WScript.Shell.Run(..., 0, $false)`）本身正确，不受影响。原文保持原样不改，以本注记为准；派单中"gui.py CREATE_NO_WINDOW / startupinfo"亦系派单方笔误，真实修复位置即上文 `apply.py::_restart_core`。
