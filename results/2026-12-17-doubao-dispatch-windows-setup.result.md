# Windows 桌面接入脚本 + 手册（dispatch-windows-setup）

## 交付

- `scripts/dispatch-task.cmd`：ASCII 注释、CRLF 行尾；支持 `submit "标题" "body.md"`、`status`、`health`。
- `docs/PLATFORM_GUIDE.md` 新增“桌面调度网关（轨道 A：投递后排队）”：起服务、CLI `--direct`、任务计划程序三种用法，HTTP/token/回环约束及轨道 B 一句话提示。
- 未修改 server/client 或 `agent-hub/` 核心。

## 脚本行为

- 从 `%~dp0..` 推导绝对仓库路径，拼接 `tools/dispatch.py`；不依赖 cwd。
- `PYTHON_EXE` 未预设时通过 `where python` 解析本机绝对路径，并检查文件存在；也可由用户预设绝对 `python.exe`。
- 日志追加到 `agent-hub/data/logs/dispatch.log`，记录 start/exit 和命令返回码；`data/` 不进 Git。
- submit 固定指派 doubao，接受标题和 body 文件；body 解析为 `%~f3` 绝对路径。status/health 调用同名 CLI 子命令。
- 无参数、未知命令、多余参数均打印用法或错误并退出 2；缺 dispatch.py、Python、body 文件同样非零退出，不执行投递。
- submit 走 HTTP；无后台服务时手册明确改用 CLI `submit --direct`。所有路径只进入轮询队列，不承诺立即执行。

## 已实测（当前 Linux 执行机）

对实际 `.cmd` 文件运行独立静态检查，结果全部通过：

```text
ASCII_OK
CRLF_OK
VARIABLE_CLOSURE_OK
ABSOLUTE_PATH_AND_COMMANDS_OK
MISSING_ARGS_USAGE_PRESENT=True
```

具体断言：

- 文件可按 ASCII 解码，无 NUL，所有 LF 都是 CRLF 的一部分。
- 排除合法 `%%I` for-loop 变量后，按现有 selftest 同类正则未发现未闭合 `%VAR`；`%~dp0`、`%~f3` 为 cmd 参数修饰语法。
- 仓库、dispatch.py、Python、日志路径及 submit/status/health 命令均存在且变量闭合。
- 不含 `git add -A`、`git add .` 或 `0.0.0.0`。
- 缺参 `:usage` 和退出 2 分支存在。

手册已核对 design/07 与 `CLI_SCHEDULING_FINDINGS.md`：轨道 A 是排队，轨道 B 需本机 `/login`，没有写凭证或夸大即时执行。

## 尚未实测 / 需要 Windows 复核

当前执行机 `CMD_EXE=NOT_AVAILABLE`，因此**没有声称 cmd.exe 真机解析已完成**。静态检查不能替代真实 Windows 的 `for /f`、路径空格和 Task Scheduler 联调。

建议在老大 Windows 上隔离验证：

```bat
cd /d "<仓库目录>"
scripts\dispatch-task.cmd
rem 预期：打印 Usage，退出 2，不投递
scripts\dispatch-task.cmd health
rem 预期：服务在线时 rc=0；离线时非零，详情在 agent-hub\data\logs\dispatch.log
scripts\dispatch-task.cmd submit "Windows 隔离冒烟" "C:\绝对路径\body.md"
rem 预期：HTTP 服务在线时生成合规任务；再由轮询工人消费
```

真机首次验证建议使用临时 body 和幂等标题，不放置任何 token 在 `.cmd` 或仓库文件中。
