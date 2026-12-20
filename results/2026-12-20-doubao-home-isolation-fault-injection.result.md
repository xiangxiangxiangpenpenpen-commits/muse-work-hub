# 家庭版一键隔离——离线故障注入矩阵与回滚完备性加固结果

> 任务：`2026-12-20-doubao-home-isolation-fault-injection`  
> 范围：DESIGN_V04 §11 第 4 步第一片；只完成离线故障注入与两个返工点，不执行 Windows 真机矩阵。  
> 基线：WorkBuddy 对外层事务独立验收 PASS 39/40 后派发；本结果不替代新的独立评审。

## 1. 两处返工修复

### 1.1 核心恢复 UNKNOWN 不再匹配中文消息

`us-env/us_env/home_isolation.py` 的 `_core_restore()` 现按 `apply_engine.ApplyError` 异常类型判定 `CORE_RESTORE_READBACK_UNKNOWN`，普通异常仍只记 `CORE_RESTORE_FAILED`。已删除 `"无法" in str(exc)` / `"状态" in str(exc)` 的中文消息启发式，英文或未来改写的 `ApplyError` 消息不会静默漏记 UNKNOWN。

本修改不改变 `apply.py`；`restore()` 抛出 `ApplyError` 时均无法确认核心已完整恢复，因此保留恢复点和 UNKNOWN，成功路径仍按原 `RestoreReport` 判定。

### 1.2 配置 inventory 只执行一次

`SandboxieLifecycle.configure()` 删除了结果被丢弃的首次 `box_inventory_command` 调用，保留一次 inventory 并立即 `assert_box_absent()`。随后仍执行完整配置计划及 `Enabled`、`ClosedFilePath`、`ClosedKeyPath` 三项逐值回读，没有跳过任何安全检查。

`home_isolation.py` 净变化仅为上述两处：655 行，LF SHA-256 `367e403524e7713c3fb2edbc7f092a8787ad003567439c5d4ea660cf9cf7af2b`。

## 2. 可重放故障注入矩阵

新增：

- `results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py`
- `results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.txt`

新驱动不是静态引用旧结果，而是先实际调用上一任务测试入口重放 46 项，再继续执行本任务 19 项新增断言，最终 **65/65 PASS，rc=0**。

新增覆盖：

1. 英文 `ApplyError` 仍按异常类型进入核心恢复 UNKNOWN；普通异常不误报 UNKNOWN。
2. 源码核验 `_core_restore()` 不再包含中文消息匹配。
3. 配置 inventory 恰好一次，配置写入和三项回读完整。
4. engage 配置阶段篡改 `transaction_id`：返回 `HOME_TRANSACTION_MISMATCH` / `HOME_STATE_UNKNOWN`，不启动、不清理、不代替他人恢复核心。
5. engage 中途损坏 `home_isolation`：保留现场，返回所有权 UNKNOWN，不盲目 terminate/delete。
6. 节点 `raw` 中放入合成 secret、password、订阅 canary：成功、恢复、沙箱异常、核心恢复异常全链均不进入状态、errors 或 unknowns；异常仅保留稳定错误码。
7. 预检失败完整回滚、删除未确认保留恢复点、正常 disengage 三类路径均核验 `isolation_active=False`；成功隔离时以 `True` 为对照。
8. 非隔离恢复点状态下，GUI `_auto_tz_allowed()` 与 `_auto_tz_check()` 均失败关闭，不触发后台时区同步。
9. 使用含空格和非 ASCII 的跨平台临时路径夹具；全程 dry-run 零状态目录写入。
10. 矩阵前后复核 apply、Sandboxie、DESIGN_V01—V04 与 `agent-hub/` 哈希不变。

测试脚本统一使用 `pathlib.Path`、显式 UTF-8 和 `splitlines`/显式 `\r\n` 夹具，不依赖 Windows/Linux 隐式换行或固定工作树路径。首次新增场景出现的 `SimpleNamespace` 缺少 `_auto_tz_allowed` 绑定属于测试夹具问题，已按 GUI 原有自测口径修正；产品代码未因此增加额外修改。

## 3. 十组零回归

实际执行：

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 PYTHONIOENCODING=utf-8 \
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
```

输出保存为 `results/evidence/2026-12-20-doubao-home-isolation-fault-injection-regressions.txt`，结果 **10/10 组 PASS，FAIL 0**：

| 回归 | 结果 |
|---|---|
| apply | 9/9 PASS |
| dns | 9/9 PASS |
| real_machine_check | 5/5 PASS |
| verify_v01 | PASS 8 / SKIP 0 / FAIL 0 |
| Sandboxie spike | 90/90 PASS（合成 inspector） |
| main v0.3 | 26/26 PASS |
| GUI | 6/6 PASS |
| GUI v0.3 | 9/9 PASS |
| 后台时区门禁 | 4/4 PASS |
| diagnostics | 5/5 PASS |

## 4. 复现方式

Linux/macOS 离线复跑：

```bash
USENV_DRY_RUN=1 USENV_PROBE_LIVE=0 PYTHONDONTWRITEBYTECODE=1 \
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 \
python3 results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py
```

Windows 11 原生 dry-run 复跑（PowerShell，仓库根目录）：

```powershell
$env:USENV_DRY_RUN = "1"
$env:USENV_PROBE_LIVE = "0"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
py -3 results\evidence\2026-12-20-doubao-home-isolation-fault-injection-matrix.py
```

本次实际取得 **Linux rc=0 / 65/65 PASS**；Windows 11 原生 dry-run 重放尚未由本方执行，需 WorkBuddy 或 CI 按上条命令补证据。此项明确留白，不能用 Linux 结果代替。

## 5. LF SHA-256 证据

哈希口径：先统一 `\r\n`/`\r` 为 `\n`，再计算 SHA-256。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `us-env/us_env/home_isolation.py` | 655 | `367e403524e7713c3fb2edbc7f092a8787ad003567439c5d4ea660cf9cf7af2b` |
| 新矩阵 `.py` | 325 | `5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424` |
| 新矩阵输出 `.txt` | 72 | `8042a6d95c6399a48d69b254c1690549061b7c61ac68016f252c9676f573794f` |
| 十组回归输出 `.txt` | 236 | `f59246bb9eaffc29f4f76610135eb764399762375e799ae7010d427e6946a5b4` |

只读边界复核：

- `apply.py`：`45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6`，未改。
- `sandboxie_backend.py`：`7f81cd9b3c27ef0b9c2e886b8125cda27124bf2acffd8df00eb092677b415ebe`，未改。
- DESIGN_V01：`d42b77d9dfe14d5f6ad1b29b933e00afc4386ca58e99f757c952b60ebef99a9f`，未改。
- DESIGN_V02：`760c34b31cd51fdcd698e6106344eb570ae5b79bd4a4aa8353343749bafcc41c`，未改。
- DESIGN_V02_ROUND3：`fb267ae43e77968b0ac155f0af7abd11e86ff62cff66f7eacf27cb54515117e9`，未改。
- DESIGN_V04：`9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6`，未改。
- `agent-hub/` 零改动；未新增依赖、未申请或填写 API key、未写入真实节点/订阅/凭据。

## 6. 未完成边界与验证方式

- **Windows 11 原生 dry-run 重放待补**：按第 4 节 PowerShell 命令执行，预期 `MATRIX_SUMMARY=65/65 PASS` 且 `rc=0`。
- **真机矩阵未执行**：没有安装或启动 Sandboxie，没有真实浏览器、节点、注册表、文件、53/DNS、TUN、防火墙或系统地区修改。
- Sandboxie 90/90 仍是合成 inspector 计划层回归；65/65 也只证明离线编排、状态机、脱敏与回滚门禁。
- 真实异步内容删除缺少独立内容根回读时仍保持 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`、UNKNOWN 和恢复点，不宣称完全恢复。
- 本交付不代表整个家庭版隔离应用已开放使用；仍需独立评审与后续受控 Windows 真机验收。
