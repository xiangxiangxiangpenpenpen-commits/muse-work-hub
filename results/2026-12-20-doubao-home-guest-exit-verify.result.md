# 家庭版来宾出口校验接线结果

任务：`2026-12-20-doubao-home-guest-exit-verify`  
基线：`74ce065`（`home-cleanup-readback` 独立 PASS 40/40 后派单）  
状态：**离线实现与合成验证完成，待独立评审；未交付，待真机复核**

## 1. 修改范围

仅修改任务允许的：

- `us-env/us_env/sandboxie_backend.py`
- `us-env/us_env/home_isolation.py`
- `us-env/REAL_MACHINE_CHECKLIST_HOME.md` §0.3 第 3 条
- 本任务文件及对应 `results/`、`results/evidence/`

未改 `apply.py`、`gui.py`、`diagnostics.py`、DESIGN、`agent-hub/`；未修改节点、子网或服务部署配置；未申请、填写或写入 API key。未执行真实 PowerShell、Start、SbieIni、代理停止/恢复、浏览器、网络、DNS 或系统修改。

## 2. engage 接线时序

`home_isolation.engage()` 现在按以下顺序推进：

1. 核心 `apply`、只读预检、配置检查、浏览器 launch 与 PID/身份回读；
2. 保存 `stage=guest_network_verifying` 和已启动浏览器 PID；
3. 调用同一 lifecycle 的 `verify_guest_network()`；
4. active 来宾探针；
5. 代理停止后来宾直连/DNS 回落探针及代理恢复回读；
6. 再次执行 active 来宾探针，确认代理路径恢复；
7. 五类检查全部通过且报告来源、事务和字段严格有效后，才写入 `phase=isolated`。

lifecycle 缺失该方法、返回缺字段/错误来源/缺检查项、任一步骤失败或 UNKNOWN，都不会进入 isolated，并进入既有 `_disengage_locked` 回滚链。进入回滚前的 `injected_unknowns` 现已并入最终 `unknowns`，不会被回滚报告覆盖。

`launch()`、`configure()`、`cleanup()`、`disengage()`、`_disengage_locked()` 的源码哈希保持不变。

## 3. 探针命令与数据来源

### 3.1 active 来宾探针

命令形态：

```text
Start.exe /box:<本事务box> /wait powershell.exe ... <transaction_id> <box> proxy_active
```

严格 JSON 字段恰好为：

- 元数据：`SchemaVersion`、`TransactionId`、`BoxName`、`Source`、`Phase`
- 出口：`ExitIP`、`CountryCode`、`ViaProxy`
- 网络门禁：`DNSViaProxy`、`DoHDirectBlocked`、`TCP53DirectBlocked`、`UDP53DirectBlocked`

约束：

- `Source` 必须为 `sandboxie_start`，`Phase=proxy_active`；box、transaction 必须属于当前事务。
- 宿主出口仅来自本次 `core_apply` 的 `ip` 字段，来源记为 `core_apply_live_geo`，只用于比较，不作为来宾证据。
- 来宾 IP 必须有效，`CountryCode=US`，并满足“与宿主不同”或 `ViaProxy=true`；宿主出口不可解析时为 `GUEST_HOST_EXIT_UNKNOWN`。
- DNS 必须经代理路径；DoH 直连必须阻断；TCP 与 UDP 53 直连必须分别阻断。
- 原始宿主/来宾 IP 不进入解析报告、事务状态或证据文件，只保留布尔结论。

### 3.2 proxy-stopped 来宾探针与恢复

宿主包装器只在核心进程身份唯一时继续，按既有核心进程形态排除 UI；随后：

1. 按 PID 停止核心并回读停止状态；
2. 通过 `Start.exe /box:<box> /wait` 启动来宾 stopped 探针；
3. 在 `finally` 中恢复核心；恢复原进程仍存活时绝不重复启动第二份核心；
4. 回读恢复进程，再重新执行 active 来宾探针。

stopped JSON 字段恰好为：

- 元数据：同 active；
- `ProxyStopConfirmed`、`ProxyRestartConfirmed`；
- `DirectConnectObserved`、`DirectDNSObserved`、`DirectExitIP`。

子探针的停止/恢复布尔值固定为 false，只能由宿主包装器在实际回读后覆盖，来宾输出不能自行声称核心已停止或恢复。任一直连、直连 DNS 或非空 DirectExitIP 均为 `GUEST_DIRECT_FALLBACK_OBSERVED`；停止/恢复未确认保持 UNKNOWN。

## 4. 严格解析与失败关闭

新增接口：

- `guest_active_probe_command()` / `guest_proxy_stopped_probe_command()`
- `normalize_exit_ip()`
- `parse_guest_active_probe()` / `parse_guest_stopped_probe()`
- `SandboxieLifecycle.verify_guest_network()` / dry-run 显式合成实现

解析拒绝：非对象 JSON、缺字段、多字段、错误 schema/transaction/box/source/phase、非严格布尔、非法 IP、非两位大写国家码。空输出、多行非 JSON、伪造宿主来源和外部事务均 UNKNOWN。

主要错误/UNKNOWN 码：

- `GUEST_NETWORK_VERIFY_UNAVAILABLE`、`GUEST_NETWORK_REPORT_INVALID`
- `GUEST_HOST_EXIT_UNKNOWN`、`GUEST_EXIT_IP_UNATTRIBUTED`、`GUEST_EXIT_COUNTRY_MISMATCH`
- `GUEST_DNS_PROXY_UNCONFIRMED`、`GUEST_DOH_DIRECT_NOT_BLOCKED`、`GUEST_PORT_53_DIRECT_NOT_BLOCKED`
- `GUEST_ACTIVE_PROBE_UNKNOWN`、`GUEST_ACTIVE_OUTPUT_UNKNOWN`
- `GUEST_STOPPED_PROBE_UNKNOWN`、`GUEST_STOPPED_OUTPUT_UNKNOWN`
- `GUEST_PROXY_STOP_UNCONFIRMED`、`GUEST_PROXY_RESTART_UNCONFIRMED`、`GUEST_PROXY_RECOVERY_UNKNOWN`
- `GUEST_DIRECT_FALLBACK_OBSERVED`
- `GUEST_RECOVERY_PROBE_UNKNOWN`、`GUEST_RECOVERY_OUTPUT_UNKNOWN`

状态新增 `guest_network_verified`、`guest_network_source`、`guest_host_source`、`guest_network_checks`。真实来源与 dry-run 合成来源分离；dry-run 不得作为真机证据。

## 5. 实际离线验证

| 验证 | 实际结果 | 证据 |
|---|---:|---|
| 续编号专项 [127]–[145] | **19/19 PASS** | `...-selftest.txt` |
| 原 46 项（三次临时迁移内） | **46/46 PASS** | `...-matrix.txt` |
| 65 项故障矩阵三次临时迁移 | **65/65 PASS** | `...-matrix.txt` |
| 原 Sandboxie 90 项 | **90/90 PASS** | `...-regressions.txt` |
| 十组回归 | **10/10 PASS，FAIL 0** | `...-regressions.txt` |
| 交付只读核验 | **37/37 PASS** | `...-verify.txt` |

专项覆盖五类通过态和失败关闭、严格 JSON、伪造来源、事务归属、缺失 lifecycle 方法、异常报告、UNKNOWN 传播、代理停止/恢复、恢复后 active 复测。

### 矩阵迁移披露

本轮 **65/65 是第三次临时迁移重放**，不是历史原文件或前两轮驱动在新契约下直接运行全绿：

- 第 38/39 项沿用上一轮清理内容根/配置节双确认迁移；
- 第 40 项沿用三要素身份夹具；
- 历史 `FakeLifecycle` 新增显式五类合成通过夹具；
- 成功顺序由 `core_apply → preflight → configure → launch` 续迁为追加 `verify_guest`；
- 其余断言逐字不变，临时文件运行后删除；原 46 项、原 65 项、身份迁移驱动、清理迁移驱动哈希均保持不变；
- 输出新增 `ACTUAL_REPLAY_PLATFORM=Linux`，不沿用旧静态平台标语冒充 Windows 原生复跑。

## 6. 真机 UNKNOWN 与验证方式

当前 UNKNOWN：

- 真实 `Start.exe /wait` 是否按预期回传沙箱内 PowerShell stdout；
- `ipwho.is`、`1.1.1.1` DoH、系统代理/TUN 路径的真实可归因结果；
- 真实 TCP/UDP 53 与 DoH 直连阻断、异步时序和超时语义；
- 多核心进程、权限不足、核心停止失败、恢复失败时的实际包装器行为；
- 代理恢复后来宾 active 复测及 GUI 真机链。

验证方式：仅由老大在受控 Windows 11 真机按清单逐项执行，保存脱敏命令、原始输出、退出码和恢复结果；不得用本 Linux/dry-run/合成 JSON 结果替代。真实环境若无法证明路径归属，应按失败关闭处理，不预设一定 PASS。

**§0.3 第 3 条已完成离线代码补证，但整体应用仍未交付，真实隔离验收尚未通过。**

## 7. 复现命令

```bash
python3 results/evidence/2026-12-20-doubao-home-guest-exit-verify-selftest.py
python3 results/evidence/2026-12-20-doubao-home-guest-exit-verify-matrix-replay.py
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
python3 results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py
```

Windows 原生复跑时应使用同一命令形态，并替换结果文件中的实际平台说明；不得静态写入 Windows PASS。

## 8. 本轮交付 LF SHA-256

以下哈希均按 LF 规范化计算；结果与自评文件不做自指哈希。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `us-env/us_env/sandboxie_backend.py` | 1152 | `1c3efe42b91cd02ba320164b35f33e6657ad7b1a00c04e7e0e1c0323db189b48` |
| `us-env/us_env/home_isolation.py` | 908 | `60db6a6b696e00a30258a17e4095ecf24aa8f0342053909aa5851877f8fec95b` |
| `us-env/REAL_MACHINE_CHECKLIST_HOME.md` | 242 | `99ebc0c608e09b6a5efc5f6264265e68de1517386ac3431417e8d31ecc8542d2` |
| `tasks/2026-12-20-doubao-home-guest-exit-verify.md` | 35 | `48a3f84d488620c565c8ace9ab663d1b0a98e9585cf9cbc91093956ec82209eb` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-selftest.py` | 358 | `2e63bf2c379f578adc4f894992ce15c0283b6e6ce94dcea9dcd2482a41dfdb37` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-selftest.txt` | 21 | `b988bff641c5f0b6ea9269b37bc4e25b10616d4bbe0ab12972d4cbd0be81af59` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-matrix-replay.py` | 125 | `1be8b75b6677d5561e1a47ab7a54ace032da8f05bd928d3e2ded84e36ac265e7` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-matrix.txt` | 81 | `875531979b020050a191fd051f6308389e31b5be22a7937b2840be8c347dea42` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-regressions.txt` | 248 | `5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py` | 250 | `285932b6b6f62c90cffa85a06a6f20d404a80aad75fa4b24b577d0bfa79d152e` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.txt` | 42 | `bf8db1f4c72bf383d480976c73f11b087e7c8151d068acf0df81ac2aca25e3f8` |

## 9. 保护文件 LF SHA-256

| 保护对象 | LF SHA-256 | 本轮状态 |
|---|---|---|
| `us-env/us_env/apply.py` | `45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6` | 未改 |
| `us-env/us_env/gui.py` | `4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b` | 未改 |
| `us-env/us_env/diagnostics.py` | `05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6` | 未改 |
| `us-env/DESIGN_V04_HOME_ISOLATION.md` | `9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6` | 未改 |
| `results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.py`（原46项） | `0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e` | 未改 |
| `results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py`（原65项） | `5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424` | 未改 |
| `results/evidence/2026-12-20-doubao-home-identity-wiring-matrix-replay.py` | `1d05a3ae4565d03540cee4ed6c5af33af2ae097251882a0773b93d09967f0597` | 未改 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-matrix-replay.py` | `86c1ce0a6cf615bf6a12c24ff76d46d43737bc99f81737087eea7153de172b57` | 未改 |
| `results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-test.py`（Sandboxie 90项） | `585a110862a0bcbf7c40170a356533e0f1cc7a042b8e667cb46250b937ec5240` | 未改 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-selftest.py` | `f4b75e47220f4d9925f18b5c2586f974d4d1924b3f881d1c2db66616705a7934` | 未改 |
| `agent-hub/MESSAGE_TO_DOUBAO.md` | `34bed267ce51cd2aabcf5ab5f434fcad7e8fc874f125ed6e826b11ed31e74ac0` | 未改 |

## 10. 交付边界

`REAL_MACHINE_EXECUTED=False`、`REAL_NETWORK_PROBE_EXECUTED=False`、`REAL_PROXY_STOP_EXECUTED=False`、`DELIVERED=False`。本文件是离线实现交付，不是 WorkBuddy 独立评审，也不是 Windows/Sandboxie/浏览器/来宾网络真机验收报告。
