# 诊断摘要防御纵深加固 + 监工提醒保护项结构性修复

- 任务：`2026-12-20-doubao-home-diagnostics-hardening`
- 执行：doubao
- 基准：`5306442`（上一诊断摘要任务已获 WorkBuddy 独立 PASS 40/40）
- 交付口径：仅离线合成状态、只读源码和本地 git 对象；Windows 原生复跑留白，未交付真实隔离应用

## 实现

### 1. 摘要失败关闭与留痕

`us-env/us_env/diagnostics.py::_home_isolation_summary()` 将来宾网络 checks 的 `dict(...)` 构造纳入分节防御：

- list、str、不可构造 Mapping 等导致构造异常时，不再让异常穿透 `collect()` / `doctor()`。
- 该分节保持 `available=True`，但 `guest_network_verified=False`、`guest_network_source=NONE`、`guest_host_source=NONE`、`guest_network_checks={}`，并向该分节 `unknowns` 追加 `HOME_GUEST_NETWORK_CHECKS_INVALID`。
- 正常 dict 和可构造 Mapping 的字段值、来源透传、严格 `is True`、防御性复制及异常兜底不变。
- 来源转换等其它新增字段若发生异常，由外层兜底返回 `available=False`、`HOME_STATUS_READ_FAILED` / `HOME_STATE_UNKNOWN`，不回显异常正文或敏感内容。
- `collect()` 与 `doctor()` 函数 AST 相对 `5306442` 完全不变，blocker、next_actions、UNKNOWN 与采集 ok 规则未改。

诊断自测续为第 7 项，新增 list / str 两种非法 checks 经完整 `collect()` 的降级断言；最终输出保留旧回归驱动识别的 `原回归口径 5/5`，累计为 7/7。

### 2. 验证器 MESSAGE 保护项降级

`results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py`：

- 从 `protected` 哈希表移除 `agent-hub/MESSAGE_TO_DOUBAO.md`，新增 `AGENT_HUB_MESSAGE_PRESENT_NONEMPTY`，只断言文件存在且 UTF-8 内容非空。
- 注释说明：监工提醒每轮授权高频更新，静态哈希没有防篡改意义。
- diagnostics 的保护哈希仅随本任务授权实现推进；其它静态保护对象及方法哈希不变。
- 原 26 个静态 `check()` 调用表达式全部保持，新增 1 个 MESSAGE 存在性调用；循环仍生成 11 项，总运行项数保持 37。

## 实际验证

| 验证 | 实际结果 | 证据 |
|---|---:|---|
| 新独立边界探针 | **14/14 PASS** | `...-selftest.py` / `...-selftest.txt` |
| 诊断自测 | **7/7 PASS** | `...-diagnostics.txt` |
| 原来宾出口交付验证器 | **37/37 PASS，failures=0** | `...-verify.txt` |
| 十组离线回归 | **10/10 PASS，FAIL 0** | `...-regressions.txt` |
| Windows 原生复跑 | **未由本方执行，留待 WorkBuddy** | `WINDOWS_NATIVE_EXECUTED=False` |

专项探针覆盖 G1 list、G2 str、G7 collect 不穿透、正常 dict 全字段不变、防御性复制、UserDict 可构造映射、不可构造 Mapping、来源转换异常、状态读取异常、collect/doctor AST 不变、验证器保护基线与既有 check 表达式不变、修改范围授权。专项首轮仅因临时 `.claim.json` 未纳入允许的路径清单出现 13/14；修正探针自身范围后 14/14，产品实现未因此改变。

### 复现命令（仓库根目录）

```bash
PYTHONPATH=us-env USENV_DRY_RUN=1 USENV_PROBE_LIVE=0 python3 -m us_env.diagnostics
python3 results/evidence/2026-12-20-doubao-home-diagnostics-hardening-selftest.py
python3 results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
```

## 保护边界

未修改 `apply.py`、`gui.py`、`home_isolation.py`、`sandboxie_backend.py`、真机清单、DESIGN、agent-hub 或任何哈希锁定的历史测试驱动。零真实网络、代理、DNS、Sandboxie、注册表、防火墙或系统配置调用；专项仅用合成状态、UserDict/BrokenMapping 和本地 git show。

## LF SHA-256 申报（先实算后落笔）

### 交付文件

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `us-env/us_env/diagnostics.py` | 348 | `3db49dd49c526b4de69d56bc569efe8a5edcae7c4b277d1c9df196506d7657bd` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py` | 267 | `af812fd159de4d260887fcc64a63ff628f7b75ff86ca9c33b2bf95d0869139a6` |
| `tasks/2026-12-20-doubao-home-diagnostics-hardening.md` | 40 | `5ab727602744690d6cd81110c9af254818b651402ceca9d9f85b2a48d9e31419` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-hardening-selftest.py` | 253 | `b914800859d91333a011387ac10d72cbf7e9b1ab17a5e199cfb0176b8d41fee4` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-hardening-selftest.txt` | 19 | `7e8cc274f4393faa9424ddd85a99fbed8893fdfc354a042537a801776ca91f3b` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-hardening-diagnostics.txt` | 8 | `ba880848f4985fde19957f85ef52693cfe998faee1adf510c263e890c0802bba` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-hardening-verify.txt` | 42 | `6c2e9dd4da056e4bb6ca0f57f3fa648d88f5de3ff42e9d42e5f9586c7e75e2a4` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-hardening-regressions.txt` | 252 | `10b28fb2301a5284443b19bfae870deac96b7ceec17278fbf561617cb85568e6` |

### 核心保护对象

| 文件 | LF SHA-256 |
|---|---|
| `us-env/us_env/apply.py` | `45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6` |
| `us-env/us_env/gui.py` | `4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b` |
| `us-env/us_env/home_isolation.py` | `60db6a6b696e00a30258a17e4095ecf24aa8f0342053909aa5851877f8fec95b` |
| `us-env/us_env/sandboxie_backend.py` | `1c3efe42b91cd02ba320164b35f33e6657ad7b1a00c04e7e0e1c0323db189b48` |
| `us-env/REAL_MACHINE_CHECKLIST_HOME.md` | `99ebc0c608e09b6a5efc5f6264265e68de1517386ac3431417e8d31ecc8542d2` |
| `us-env/DESIGN_V04_HOME_ISOLATION.md` | `9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6` |
| `agent-hub/MESSAGE_TO_DOUBAO.md`（授权高频更新，本方未改） | `a65c5b5b0574b70c5ec91db160eb0a19c0170c1017e08c9bcde55a844c9af9c4` |

历史 46 项、65 项矩阵、身份/清理迁移、Sandboxie 90 项、清理专项及十组回归驱动均保持基准哈希；详细预期值仍由 37 项验证器逐项核验。结果、自评不做自指哈希；索引和看板由工具生成。

## 真机边界

本交付只证明诊断防御纵深与验证器结构性修复，不证明真实 Sandboxie、浏览器文件/注册表隔离、来宾 IP/DNS/DoH/53 阻断、代理停止无直连或恢复已经验收。Windows 原生复跑由 WorkBuddy 下轮补齐；整体应用仍未交付。
