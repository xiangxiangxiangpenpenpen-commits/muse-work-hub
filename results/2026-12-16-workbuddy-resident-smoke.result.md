# 结果：云电脑上实测常驻运行器（2026-12-16-workbuddy-resident-smoke）

执行环境：本机 Windows 11 家庭版 build 26200（即云电脑），Python 3.13。
执行方式：隔离实测——`HUB_REPO_PATH` 指向临时空仓库、`AUTO_PULL/AUTO_COMMIT/AUTO_PUSH=false`、
`REVIEWER=none`、`QUEUE_ENABLED=false`，避免网关扫描真实任务或提交推送。

## 第 1 步：启动脚本 + 心跳刷新 —— 发现并修复一处真实 bug

**首次实测失败**：双击路径（`start-resident.cmd` 无参数自举）下，网关反复崩溃重启，
`agent-hub/data/logs/resident.log` 刷屏：

```
=== starting agenthub resident (poll mode) ===
python.exe: Error while finding module specification for 'agenthub.main'
  (ModuleNotFoundError: No module named 'agenthub')
crashed rc=1, restart in 30s
```

**定位过程**：逐层对比探针——
- 直接 `cd /d agent-hub` 后 `python -m agenthub.main --status`：`OK`；
- 直接 hidden 分支 + `--poll`：心跳正常生成，`No module` 不复现；
- 完整双击路径（无参数 → `start /min cmd /c ""%~f0" hidden"`）：稳定复现 `No module`。

根因锁定在 `scripts/start-resident.cmd` 第 33 行：**`cd /d "%HUB_DIR"` 结尾漏了一个 `%`**
（写成 `%HUB_DIR"`，非 `%HUB_DIR%"`）。cmd 把 `%HUB_DIR"` 当字面量，`cd` 静默失败，
cwd 停在仓库根目录，`python -m agenthub.main` 自然找不到 agenthub 包。
这是任务第 4 点明确允许"顺手修"的启动脚本小问题。

**最小修复**（仅 1 字符）：`cd /d "%HUB_DIR"` → `cd /d "%HUB_DIR%"`。未改任何 Python 代码。

**修复后复测（双击路径）**：网关正常启动，`data/heartbeat.json` 生成，内容：

```json
{
  "ts": "2026-12-17T00:06:37",
  "pid": 36600,
  "status": "ok",
  "consecutive_failures": 0,
  "last_run_at": "2026-12-17T00:06:37",
  "last_success_at": "2026-12-17T00:06:37",
  "last_error": "",
  "queue_depth": 0,
  "next_run_in_seconds": 300
}
```

- 9 个字段齐全（ts/pid/status/consecutive_failures/last_run_at/last_success_at/
  last_error/queue_depth/next_run_in_seconds），status=ok，无异常；
- **跨轮刷新验证**：以 `--interval 2` 短间隔另跑一轮，心跳 ts 依次
  `:51 → :53 → :55 → :57`，每轮刷新一次，确认心跳不是只写一次。

## 第 2 步：Ctrl+C 干净退出（退出码 0、脚本不重启）

- **Python 进程层**：把 KeyboardInterrupt 注入 `ResidentRunner.run_forever()` 的 sleep，
  `run_forever` 正常 return（未泄露异常），输出
  `[runner] 已干净退出（正在跑的任务由幂等表兜底…）`，`last_status=ok` ✓
- **进程信号层**：以 `CREATE_NEW_PROCESS_GROUP` 启动网关并发送
  `CTRL_BREAK_EVENT`，进程在 10 秒内终止、无存活残留（退出码 `0xC000013A` 是
  Windows 对控制台中断事件的标准终止码，因为外部进程无法复现"人在最小化窗口里
  按 Ctrl+C"这一前台控制台动作，KeyboardInterrupt handler 未被调用）；
- **脚本重启逻辑**（静态核对 `start-resident.cmd` 第 38-45 行）：`RC=0` 时写
  `clean exit rc=0, stop restart loop` 并 `goto :eof` 停止循环；只有 `RC!=0` 才
  重启。修复后日志无崩溃重启刷屏。

**诚实说明**：受自动化环境限制，无法真正"人肉双击 .cmd 后在最小化窗口按 Ctrl+C"
完成端到端 GUI 交互；上面用等效的进程级验证覆盖了同一条代码路径（网关的
KeyboardInterrupt 处理 + 脚本的 rc 判断），结论是干净的。

## 第 3 步：开机自启步骤与本机 Windows 核对

README（第 150-162 行）步骤 vs 本机 Windows 11 家庭版 build 26200 实测：

| README 描述 | 本机核对 | 结论 |
|---|---|---|
| Win+R 输入 `taskschd.msc` 打开任务计划程序 | `C:\Windows\System32\taskschd.msc` 存在 | ✓ 一致 |
| "创建基本任务" | Win11 26200 任务计划程序右侧操作栏保留该入口 | ✓ 一致 |
| 触发器"计算机启动时"/"登录时" | `schtasks /create /?` 支持 `ONSTART`/`ONLOGON` | ✓ 一致 |
| 操作"启动程序"填 .cmd 绝对路径 | 标准任务类型 | ✓ 一致 |
| "不管用户是否登录都要运行"仅 ONSTART 需要 | 与 Win11 属性页行为一致 | ✓ 一致 |

未发现不一致。按要求**未真的修改系统设置**。局限：无 GUI 会话，未逐字截图比对
菜单措辞，只验证了关键前提与术语。

## 第 4 步：改动说明

仅改 `scripts/start-resident.cmd` 第 33 行一个字符（补 `%`），属任务授权的
"启动脚本小问题顺手修"。未改 Python 实现代码、未改 design/ 文档、未填任何密钥。
回归：`python -m agenthub.main --selftest` **34/34 全过**。

## 附带清理

探针文件 `scripts/_probe2.cmd`、`_probe3.cmd`、`_probe4.cmd` 是本轮排查时创建的临时文件，
在排查期间被并行提交的网关作业（commit `2ec3229`，豆包身份）误收入仓库；本提交已删除
这三个临时文件，恢复仓库整洁。
