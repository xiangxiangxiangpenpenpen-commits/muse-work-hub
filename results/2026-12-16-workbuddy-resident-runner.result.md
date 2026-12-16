# 实现常驻运行器（网关一直跑着）

- 执行：WorkBuddy 本体（local，不走 API 网关，不计费）
- 完成时间：2026-12-16 23:55
- 来源任务：`tasks/2026-12-16-workbuddy-resident-runner.md`
- 前置：N7 成本看板（fbb7c41）已落地，无冲突

## 交付清单

| 文件 | 改动 |
|---|---|
| `agent-hub/agenthub/resident.py` | 新增：ResidentRunner（单轮异常隔离 + 指数退避节流 + 心跳落盘 + 干净停机） |
| `agent-hub/agenthub/main.py` | `--poll` 改走 ResidentRunner 主循环；`--status` 新增"常驻运行器健康"段；selftest 扩到 28 用例（新增 26-28） |
| `agent-hub/agenthub/audit.py` | 扩枚举：新增 `runner_error` 事件（先例 cost_alert，06 号枚举没有就扩） |
| `scripts/start-resident.cmd` | 新增（仓库根目录）：后台最小化启动 `--poll`、日志落盘、崩溃自动重启（循环 + 退避） |
| `agent-hub/README.md` | 新增"常驻运行器"章节：启动/停止说明 + 任务计划程序开机自启步骤（只写步骤，未改系统设置） |

## 实现要点（对齐任务 4 项要求）

### 1. 单轮异常不死进程
- `ResidentRunner.run_cycle()` 把队列消费（pre_run）与 `hub.run_once()` 包进一个 try——任何 `Exception` 只影响本轮：连续失败计数 +1、打印摘要、写审计 `runner_error`（detail 走审计白名单，脱敏 + 200 字符截断），进程继续下一轮；
- `KeyboardInterrupt` 刻意**不**被吞（它是 BaseException，不被 `except Exception` 捕获），由主循环专门处理 → 干净退出。

### 2. 退避节流
- 下一轮等待 = 基间隔 × 2^连续失败次数，**封顶 1800 秒**（`BACKOFF_CAP`），不会死循环刷屏；
- 成功一轮即清零连续失败计数，回到基间隔；
- 基间隔沿用现有 `--interval` 参数（默认 300s），无新配置负担。

### 3. 健康信号
- 每轮结束**原子写** `agent-hub/data/heartbeat.json`（tmp + `os.replace`，防半行损坏），字段：ts / pid / status / consecutive_failures / last_run_at / last_success_at / last_error / queue_depth / next_run_in_seconds；
- `--status` 读取心跳展示：上次运行时间、状态、上次成功时间、连续失败次数、队列深度、最近错误；`QUEUE_ENABLED=true` 时额外显示实时队列深度；
- 心跳文件在 `data/` 下（.gitignore 已排除，`git check-ignore` 此前已验证），不进 git。

### 4. 启动脚本（`scripts/start-resident.cmd`）
- 双击运行：自重启为最小化窗口（`start /min`），后台跑 `python -m agenthub.main --poll`；
- 日志追加写 `agent-hub/data/logs/resident.log`（data/ 内，不进 git）；
- **崩溃自动重启**：python 退出码非 0 → 等 30 秒重启（脚本层循环 + 固定退避，与进程内指数退避互补）；
- **干净停机不误重启**：Ctrl+C → 网关捕获后以退出码 0 退出 → 脚本判断 rc=0 直接结束循环；
- 脚本内注释用英文（避免 Windows 代码页把中文注释写成乱码），中文文档在 agent-hub/README.md。

### 5. 干净停机
- Ctrl+C 在网关内被 `run_forever` 捕获，打印退出说明后正常返回（退出码 0）；
- 正在跑的任务由幂等表兜底（design/03）：claimed 超过 600s 无心跳自动回收为 failed，下一轮可重试——退出说明里已向用户打印该语义。

## 验证

- `--selftest` **28/28 全过**（exit 0），新增：
  - [26/28] 单轮异常不死：run_once 抛异常 → 状态 failed、审计 runner_error 落盘（含错误摘要）、进程继续；下一轮恢复 → 连续失败清零；
  - [27/28] 退避节流：基间隔原样 / 1 次失败 ×2 / 超限封顶 60（用例内 cap）/ 极端次数仍封顶 / 清零回基间隔 / run_cycle 真实路径联动；
  - [28/28] 心跳写盘：失败与成功两种状态的字段断言（pid、last_run_at、last_error 清空、next_run_in_seconds）、损坏 JSON 与缺失文件容错返回 None。
- **真实链路冒烟**：临时仓库 + 真实 Hub + 真实 Registry 跑一轮 `run_cycle()` → 状态 ok、heartbeat.json 九个字段齐全、queue_depth=0、next_run_in=5；
- `--status` 实测新增"常驻运行器健康"段（无心跳时给出友好提示）。

## 不确定处与验证方式

1. **脚本层重启的固定退避（30s）**：进程内已是指数退避封顶 1800s，脚本层固定 30s 只是兜住"进程整体崩溃"（如 Python 环境损坏）。若云电脑上出现"崩溃→30s→再崩溃"的循环，resident.log 会连续记录，可直接定位。
2. **任务计划程序步骤**：按 Windows 11 当前 UI 编写（taskschd.msc 基本任务向导），不同 Windows 版本菜单措辞可能略有差异；验证方式 = 按步骤操作后看 heartbeat.json 是否开始刷新。
3. **极短周期下 heartbeat 写盘频率**：每轮一次，当前 300s 间隔下无写放大问题；若未来把基间隔调到秒级，需改为 N 轮写一次。

## 给 Muse 的确认点

- **单轮失败只影响本轮、不杀进程**：✅（selftest 26 验证：异常后进程继续、恢复即清零）；
- **心跳与 --status 真实反映运行状态**：✅（selftest 28 + 真实链路冒烟；--status 已展示心跳）；
- **启动脚本开箱可用、测试全过**：✅（28/28；脚本双击即可跑，开机自启只给步骤未改系统）。
