# WorkBuddy 预复核证据（PROJECT_DOCS 审计，2026-12-18 16:45）

> 说明：正式评审 `results/2026-12-18-workbuddy-project-docs-verify.review.md` 需等豆包审计结果落地后出。本文件是 WorkBuddy 在等待期间先行完成的只读核查证据，供正式评审引用。执行机：Windows 11 build 26200，Python 3.14（miniconda3，带 tkinter）。

## 1. §6 十条自测命令实跑结果（离线 / dry-run，零系统改动）

| 命令 | rc | 关键输出 |
|---|---|---|
| `python -m us_env.nodes` | 0 | nodes 自测通过 10/10 |
| `python -m us_env.health` | 0 | health 自测通过 4/4 |
| `python -m us_env.apply --selftest` | 0 | apply 9/9（含 geo 兜底 + 隐藏重启） |
| `python -m us_env.dns --selftest` | 0 | dns 9/9 |
| `python -m us_env.time_sync --selftest` | 0 | time_sync 11/11 |
| `python -m us_env.browser_profile --selftest` | 0 | browser_profile 10/10 |
| `python -m us_env.tray` | 0 | tray 单实例唤醒通信正常 |
| `python -m us_env.main --selftest-v03` | 0 | v0.3 模块 26/26 |
| `python -m us_env.gui --selftest` | 0 | gui 6/6 |
| `python -m us_env.gui --selftest-v03-gui` | 0 | GUI v0.3 接线 9/9 |

额外：`python tools/verify_v01.py` → PASS 8 / SKIP 0 / FAIL 0（脚本尾部"SKIP 项为..."是固定提示语，非实际 SKIP）。

## 2. 真机数据核查

- `pythonw.exe`：`C:\Users\EDY\miniconda3\pythonw.exe` 存在（103752 字节）——start-admin.bat 无框启动路径成立。
- 桌面快捷方式 `一键纯净隔离.lnk` 存在。
- 真实节点实测：总节点 63、美国节点 63、伪节点 0；纯净度分布：常规 31 / 低倍率共享 32；被判低倍率样例均为名称含"0.1倍"，判定准确无退误伤。
- 历史修复回归：mihomo 隐藏窗口重启（apply.py:473-483 + 1176 离线断言）、GeoIP ip-api 兜底（apply.py:860-916）在 72c7d0b 大改中均完好保留。

## 3. 重点复核：diagnostics.doctor() 缺口（待豆包定性后比对）

文档 §3 表格列 `diagnostics.py : doctor()`。待豆包在审计任务中核实 `collect()` 与 `doctor()` 的关系。WorkBuddy 预核查意见：以实际文件为准，不预设结论。

## 4. 抽查：45 秒后台时区守护 `_tick_auto_tz`（§2.2 调用链）

逐行核验 gui.py:717-744：
- 线程安全：`SingleInstanceServer` 唤醒回调用 `self._queue.put(self.show_from_tray)`（gui.py:674），跨线程安全；
- 异常兜底：check() 内 try/except pass（gui.py:722-735），守护线程不会因单次异常死掉；
- 续期：`self.after(45000, self._tick_auto_tz)`（gui.py:737）在 if 内，退出后不再续期；
- 数据新鲜度：`collect_status(force_live=False)` 每次真实查出口 IP（apply.py:975-1008），无缓存空转。

**发现缺口（设计边界加固项，非功能错误）**：缺"已成功隔离"门禁。`auto_tz_var` 默认 True（gui.py:761）、`_last_auto_ip` 初始空（gui.py:659）、`on_apply` 成功后未置隔离标志（gui.py:983-1015），触发条件仅 `mode==real and not busy and auto_tz_var.get()`。管理员启动后即使用户未点一键隔离，45s 后也可能用本机原始出口 IP 时区静默改系统时区；且 `sync_timezone_to_exit()` 独立调用不写快照（apply.py:763-796），restore 覆盖不到。已写入独立评审 `results/2026-12-18-workbuddy-oneclick-clean-review.md`，留档下轮派修。

## 5. 待决策项（不擅自定方向）

沙箱路线（家庭版无 Sandbox）、DNS 真机泄漏（出口境外 / 解析器曾落中国电信）等现实状态未在 PROJECT_DOCS.md 覆盖，属用户决策项，WorkBuddy 未改代码未定方向。
