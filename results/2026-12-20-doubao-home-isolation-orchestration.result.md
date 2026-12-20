# 2026-12-20-doubao-home-isolation-orchestration 结果

- 指派：doubao
- 范围：DESIGN_V04 §11 第 3 步剩余——家庭版一键隔离外层事务、GUI 与 diagnostics 接线
- 当前结论：**离线实现与故障注入完成，等待 WorkBuddy 一次独立验收**
- 交付口径：`delivered=False`；本结果不是 Windows / Sandboxie / 浏览器 / 节点 / 出口 IP / DNS 真机验收，也不表示整个隔离应用已开放使用

## 1. 实现内容

### `us-env/us_env/home_isolation.py`（新增）

提供稳定入口 `engage(node)`、`disengage()`、`status()`，并保留仅供离线故障注入的关键字依赖参数。

- `engage()` 严格按“核心九步隔离 → Sandboxie 只读预检 → 独立沙箱配置/启动”执行；预检、配置、启动任一失败都进入统一回滚，不退化为无沙箱成功。
- 每次事务生成规范 UUID，经 `make_transaction_spec()` 创建独立 `SandboxSpec`；沙箱名使用 `UsEnv_` 命名空间，沿用默认 `ClosedFilePath` / `ClosedKeyPath`。
- 真实命令执行器只消费 `sandboxie_backend.py` 的参数数组，不使用 `shell=True`；配置逐值回读，启动要求 `/listpids` PID 回读。
- `disengage()` 依次尝试本事务 terminate、PID 回读、delete_sandbox 和核心恢复；单项失败不会跳过后续安全撤销。
- 每轮恢复独立判定。UNKNOWN 重试不会把上一轮错误重新带入，也不会在核心已恢复后重复 restore。
- 核心恢复点继续使用既有 `apply-state.json` / `apply._DRY_BACKEND.snapshot_data`，增加受约束的 `home_isolation` 元数据；没有另建第二套状态文件。
- `status()` 覆盖 `not_delivered/未交付`、`engaging/隔离中`、`isolated/已隔离`、`rolling_back/回滚中`、`failed/失败`、`unknown/UNKNOWN`，并返回恢复点、核心恢复、错误与 UNKNOWN 标记。
- 非本模块所有的历史核心状态不被盲目接管或清除；状态损坏、归属不明、沙箱清理不明均失败关闭。
- dry-run 使用内存核心与内存生命周期 fixture；默认 dry-run 预检失败关闭，不创建状态目录、不执行外部命令。

### `us-env/us_env/gui.py`（相关接线）

- 新增 v0.4 “一键隔离 / 一键恢复”按钮、六态状态显示与托盘入口。
- 复用既有节点选择、后台线程、日志、忙碌锁和管理员确认；没有引入 Tkinter 以外的新依赖。
- `Backend.home_engage()/home_disengage()/home_status()` 复用 `_v03_guard()`，非 real 模式强制 dry-run。
- 弹窗明确区分“编排阶段完成”和“真机已交付”；失败、UNKNOWN 与恢复点不会显示成完全恢复。

### `us-env/us_env/diagnostics.py`（相关接线）

- `doctor()` / `collect()` 公共签名不变。
- 新增 `home_isolation` 只读摘要：阶段、活动标记、恢复点、核心恢复、错误、UNKNOWN 和 `delivered`。
- UNKNOWN / 未完成的非活动恢复进入 blockers 与 next_actions；`ok` 仍只表示诊断采集完成，不代表真机可用。

## 2. 新增故障注入证据

执行：

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 USENV_DRY_RUN=1 \
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.py
```

结果：**46/46 PASS，RC=0**。完整输出：

- `results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.txt`

覆盖六态 schema、严格 engage 顺序、独立 UUID/沙箱、默认闭路径、成功恢复、预检失败整体回滚、配置/启动失败回滚、terminate/delete 失败仍继续后续撤销、UNKNOWN 保留与重试、核心恢复失败保留原快照、历史状态保护、PID/删除回读边界、GUI/diagnostics 接线，以及全程零外部命令、零状态目录写入。

测试中还封死 `subprocess.run`，并在测试前后比对 `apply.py`、`sandboxie_backend.py`、全部 `DESIGN_V0*.md` 与 `agent-hub/` 的 LF 内容哈希，均保持不变。

## 3. 既有回归证据

执行：

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 USENV_DRY_RUN=1 USENV_PROBE_LIVE=0 \
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
```

最终结果：**10/10 组 PASS，0 FAIL，RC=0**。完整输出：

- `results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.txt`

| 套件 | 最终结果 |
|---|---:|
| apply | 9/9 PASS |
| dns | 9/9 PASS |
| real_machine_check | 5/5 PASS |
| verify_v01 | PASS 8 / SKIP 0 / FAIL 0 |
| Sandboxie adapter spike | 90/90 PASS |
| main v0.3 | 26/26 PASS |
| GUI 基础 | 6/6 PASS |
| GUI v0.3 接线 | 9/9 PASS |
| GUI 后台时区门禁 | 4/4 PASS |
| diagnostics | 5/5 PASS |

口径说明：Sandboxie 90 项沿用其合成 Windows inspector，以覆盖真实解析分支；不对该套件额外强制 `USENV_DRY_RUN=1`。首轮回归驱动因额外强制 dry-run 得到 87/90，属于测试驱动口径不一致，未修改 spike 或产品代码；按原套件口径完整重跑后为上述 90/90。其余核心、GUI、诊断均强制 dry-run，所有套件均未做真实系统修改。

## 4. LF SHA-256

| 文件 | LF SHA-256 |
|---|---|
| `us-env/us_env/home_isolation.py` | `c58de010ccaacf0ca81347e78ad57448d755a28f745a9f073753ee93ff686f6c` |
| `us-env/us_env/gui.py` | `657c243bca2b193eebef8c603944e6ee677a691a92c801340055b174829d25d0` |
| `us-env/us_env/diagnostics.py` | `425a83ed4ae3c43a0700d65ffc2b4b142d62b3e1b7f86400ee85886ca96fd1a6` |
| 新增故障注入 `.py` | `0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e` |
| 新增故障注入 `.txt` | `06e31f21e972fd84a6d459621d2f10ed0dfa474e2c978c8abfd32f1c7cbbba9b` |
| 新增回归驱动 `.py` | `7f3302c3e93ff325c378565246306165f8a7d9a117a26147b485c9f927284f2f` |
| 新增回归输出 `.txt` | `f59246bb9eaffc29f4f76610135eb764399762375e799ae7010d427e6946a5b4` |
| 只读 `apply.py`（未改） | `45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6` |
| 只读 `sandboxie_backend.py`（未改） | `7f81cd9b3c27ef0b9c2e886b8125cda27124bf2acffd8df00eb092677b415ebe` |
| 只读 DESIGN_V04（未改） | `9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6` |

## 5. 明确未完成 / 下一轮验证方式

1. **没有执行真实 Sandboxie 启动、终止、删除、浏览器进程隔离、文件/注册表拒绝读取、出口 IP 或 DNS 真机矩阵。** 下一轮需在受控 Windows 11 家庭版管理员环境按 DESIGN_V04 §11 第 4 步执行，并保留原生命令输出、PID/映像路径/StartTime、Canary 与公网 DNS 证据。
2. `delete_sandbox` 的零退出码不等于异步内容删除完成。默认真实清理在缺少本事务文件根回读时返回 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`，保留恢复点；下一轮须实现并验证独立 Canary/内容根回读，不能用 dry-run 解除该 UNKNOWN。
3. GUI 正式真实入口仍属未交付；没有部署许可记录或任何预检缺口时会失败关闭。不得在界面上把本轮离线结果写成“已经可以使用”。
4. 本任务不改 `apply.py`、`sandboxie_backend.py`、DESIGN_V01—V04、`agent-hub/`，不安装 Sandboxie、不连接真实节点、不读取真实订阅、不申请 API key、不执行真实 DNS/TUN/注册表/防火墙修改。
