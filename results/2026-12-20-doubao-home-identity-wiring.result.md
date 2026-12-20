# 2026-12-20-doubao-home-identity-wiring 结果

- 指派：doubao；认领锁已建立，交付后释放
- 范围：`SandboxieLifecycle.launch()` 三要素接线，以及 WorkBuddy P10 无时区 WMI 严格化返工
- 结论：**离线实现、续编号专项、P1–P10、65 项迁移重放及十组回归完成，待独立评审**
- 边界：全部身份数据均为合成 `QueryResult`；未执行 PowerShell、真实进程查询、Sandboxie、浏览器、网络或系统修改，应用仍未交付

## 1. 启动与观测接线

`home_isolation.py` 的真实 `SandboxieLifecycle.launch()` 现在执行：

1. 启动前读取 `/listpids`，保存沙箱既有 PID 基线；解析或查询失败输出 `PROCESS_PID_ENUM_UNKNOWN`。
2. 启动浏览器后轮询 PID，只选取相对启动前基线新增的 PID，避免把 box 内旧进程当成本次启动对象。
3. 对新增 PID 采集首次身份，作为启动身份基线；随后再次独立读取 PID 和身份，作为当前观测。
4. 以 `expected_identities=` / `observed_identities=` 调用严格 `process_identity_confirmed()`。两张表都缺失时显式跳过该兼容入口，避免 `None/None` 落入旧四参数 PID-only 分支。
5. 失败时通过 `process_identity_report()` 取得脱敏原因码，统一抛出 `SANDBOX_BROWSER_IDENTITY_UNKNOWN`，同时保留报告中的具体 `errors` / `unknowns`；成功结果增加 `identity_mode=pid_image_start_time` 和 `browser_identity_readback` 步骤。

Start.exe 不提供“启动前已知新 PID 的创建时间”证据，因此实现采用“启动前 PID 集合基线 + 启动后新增 PID 首次身份基线”，没有虚构启动前不存在的进程身份。`engage()` / `disengage()` 核心事务语义未改。

## 2. 后端采集接口与 P10 修复

- 新增 `process_identity_command(pids)`：固定 PowerShell 参数数组，PID 经类型、范围、数量和去重校验后仅作为整数参数传递；不拼接动态脚本、不使用 `shell=True`。
- 固定查询计划按 PID 只读 `Win32_Process` 的 `ProcessId`、`ExecutablePath`、`CreationDate`，输出 UTC ISO StartTime JSON。这里只新增命令计划，本轮没有执行它。
- 新增 `parse_process_identities()`：非法 JSON、重复/非法 PID 或根结构错误返回 `None`；单条记录缺路径或时间保留为字段 `None`，交由三要素报告输出对应 PID 的 UNKNOWN。
- `SandboxieLifecycle(identity_inspector=...)` 支持注入 `run(command) -> QueryResult` 合成 inspector；缺省真实执行路径仍只运行 backend 生成的固定命令。
- P10：14 位数字前缀且没有 `Z`/`±UUU` 的 WMI 同形字符串直接返回 `None`，不再落入 Unix 秒分支；带时区 CIM、负偏移、ISO 和既有 10 位 Unix 秒口径不变。原 WorkBuddy edge 文件未改，新证据 P1–P10 为 **10/10 PASS**。

## 3. 失败关闭可观测性

| 场景 | 结果 |
|---|---|
| 无身份接口或默认后端空输出 | `BROWSER_PROCESS_IDENTITY_UNKNOWN` + EXPECTED/OBSERVED UNKNOWN；不调用 PID-only 兼容分支 |
| 当前观测缺记录 | `PROCESS_IDENTITY_OBSERVED_UNKNOWN:<pid>` |
| 单条记录缺 StartTime | `PROCESS_START_TIME_UNKNOWN:<pid>` |
| 映像路径不匹配 | `PROCESS_IMAGE_MISMATCH:<pid>` 进入 `errors` |
| 启动前/回读 PID 枚举非法 | `PROCESS_PID_ENUM_UNKNOWN`，不采集或放行 |
| 14 位无时区 WMI 同形时间 | `PROCESS_START_TIME_UNKNOWN:<pid>`，同形基线也不能放行 |

报告和异常只保留稳定原因码及 PID，不保存或回显映像路径、StartTime 正文。

## 4. 实际测试与历史夹具迁移

从仓库根目录执行：

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 python3 results/evidence/2026-12-20-doubao-home-identity-wiring-selftest.py
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 python3 results/evidence/2026-12-20-doubao-home-identity-wiring-edge.py
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 python3 results/evidence/2026-12-20-doubao-home-identity-wiring-matrix-replay.py
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 USENV_DRY_RUN=1 USENV_PROBE_LIVE=0 python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 python3 results/evidence/2026-12-20-doubao-home-identity-wiring-verify.py
```

实际结果：

- 续编号 **[105]–[114] 专项 10/10 PASS**；覆盖启动前基线、严格匹配、观测缺失、无接口/空输出不回退、映像不匹配、P10/P9、旧调用迁移、部分记录和非法 PID。
- WorkBuddy P1–P9 原口径 + 修复后 P10：**10/10 PASS**；上一轮专项 **14/14 PASS**，原 Sandboxie **90/90 PASS**。
- **65/65 PASS（迁移重放）**：历史第 40 项只提供固定 PID，且启动前后都返回同一 PID，与新“启动前基线 + 严格身份”契约不兼容，原文件直接运行会在该项按预期 UNKNOWN 中止。
- 为不改哈希锁定历史证据，`...-matrix-replay.py` 仅在 `results/evidence/` 创建临时副本，把第 40 项替换为 `0→1` PID 序列和两次合成三要素 `QueryResult`；其余断言逐字不变，运行后删除临时文件并复算原脚本哈希。故本交付不把“原文件直接运行”伪报为 65/65。
- 十组回归 **10/10 PASS、FAIL 0**；只读交付核验 **20/20 PASS**。核验器在 Windows 原生运行时会按当前平台输出重放状态，不再固定打印 PENDING。
- 看板刷新后为任务 140、独立评审完成 110、待独立评审 26；`repo_doctor.py` 最终为**确定问题 0、工具限制 0**，本任务仅保留正常的待独立评审提示。

## 5. LF SHA-256

| 文件 | LF SHA-256 |
|---|---|
| `us-env/us_env/sandboxie_backend.py` | `30cff43083102eaafac0eaf5d62cec977f5b508d9dd5960f03527587f62cbd07` |
| `us-env/us_env/home_isolation.py` | `f105c1710259abc0b13816f9482720b327c3cf04891e1a39be2880ce58dd41f2` |
| `us-env/REAL_MACHINE_CHECKLIST_HOME.md` | `73bd217a736a85e762c88c171add826c4884765d9c4f1a15ee567d7921a76dbc` |
| `tasks/2026-12-20-doubao-home-identity-wiring.md` | `2def330d259961c9c5f1d4eadf9759942cdb174def679fa594ce2c3f3443a0ab` |
| 专项 `.py` / `.txt` | `be16357144513a7459c4bae3f5c4445f786d5becb3cbac225242b7fde30e1c32` / `fcc4585d85e0896e1c031e0e908aa5457ad5c6664247ea987fe29ddce354f38a` |
| 新 edge `.py` / `.txt` | `53d0b97fdd7847a1573017e69dfab138ed4f48a2f10d2f1097699a54b7e21596` / `5048b6b6ee9779dfee95e0e1f0d557bb414bd5d7d040ba8ac5dbdffca16d2cd8` |
| 矩阵迁移驱动 `.py` / 输出 `.txt` | `1d05a3ae4565d03540cee4ed6c5af33af2ae097251882a0773b93d09967f0597` / `e4c464d5a1a5f6189ccd870c326259b11af1ca42b25ecdef2ebfa8bde3491502` |
| 十组回归输出 | `5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d` |
| 核验器 `.py` / `.txt` | `1abf8c5d2b56e3f25b65cfad28d820348d536fd92797c2806b09482a224282b2` / `8a7dab01b04131527aff810787bb1653ef90caf9d8227c2e9f37d662ea04e025` |
| 锁定 WorkBuddy 原 edge（未改） | `d6ebbd462aeaba37a2c0cafdecc9a0ad8c680f20bb7faac547e6cbba8328b5ca` |
| 锁定原 46 项脚本 / 65 项矩阵（未改） | `0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e` / `5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424` |
| 保护 `apply.py` / `gui.py` / `diagnostics.py`（未改） | `45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6` / `4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b` / `05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6` |
| 保护 DESIGN_V04（未改） | `9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6` |

## 6. 尚未完成与验证方式

- Windows 11 原生复跑由 WorkBuddy 下轮补齐；本 Linux/合成 inspector 结果不替代该项。
- 真实 CIM 字段序列化、权限不足时路径/StartTime 缺失、PID 复用和同名宿主进程仍须真机复核。验证时按清单 §0.3 第 2 条保留两次 PID/身份只读输出，并与预期浏览器路径逐项比对。
- 本任务没有执行真实进程查询或 Sandboxie 生命周期，也没有完成浏览器文件/注册表隔离、来宾出口 IP/DNS、删除回读等真机验收；`delivered=False`。
