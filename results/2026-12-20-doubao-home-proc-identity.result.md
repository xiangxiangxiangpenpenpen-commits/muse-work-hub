# 结果：2026-12-20-doubao-home-proc-identity

## 结论

已完成进程身份 **PID + 映像路径 + StartTime** 三要素离线补证，自评 **PASS 39/40**。新增 `process_identity_report()` 提供结构化 `errors/unknowns`；`process_identity_confirmed()` 追加可选身份表参数，旧四参数调用仍走原 PID 子集分支且返回值不变。

本交付没有执行真实进程查询、PowerShell/tasklist/wmic 或 Sandboxie 操作。Windows 11 原生重放待 WorkBuddy 按任务授权补齐，真机链路仍未交付。

## 实现

### 三要素与失败关闭

- `expected_identities` 为启动时基线，`observed_identities` 为当前注入/枚举观测，均按 PID 键控；记录字段为 `image_path`、`start_time`。
- PID 必须存在于严格解析的沙箱枚举中；映像路径必须在启动基线、当前观测和 `spec.browser_path` 三方规范化后一致，Windows 路径比较大小写不敏感。
- StartTime 支持带时区 ISO 8601、WMI/CIM `CreationDate`、UTC `datetime` 和 Unix 秒。无时区时间、非法值、NaN/无穷值及溢出值均不猜测本地时区，按 UNKNOWN 失败关闭。
- `PROCESS_START_TIME_TOLERANCE_SECONDS = 1.0`：只兼容整秒 WMI/工具输出与带小数的 Windows API 表示及精度截断；`<=1.0` 秒通过，`>1.0` 秒拒绝。
- 报告只暴露状态、PID、容差和原因码，不包含路径或 StartTime 正文。

| 情况 | 布尔结果 | 可观测原因示例 |
|---|---|---|
| PID、路径、StartTime 全部匹配 | True | `errors=[]`、`unknowns=[]` |
| PID 复用且映像不同 | False | `PROCESS_IMAGE_MISMATCH:<pid>` |
| StartTime 超容差 | False | `PROCESS_START_TIME_MISMATCH:<pid>` |
| 映像缺失或非法 | False | `PROCESS_IMAGE_UNKNOWN:<pid>` |
| StartTime 缺失、无时区或不可解析 | False | `PROCESS_START_TIME_UNKNOWN:<pid>` |
| 基线/当前身份记录缺失 | False | `PROCESS_IDENTITY_EXPECTED_UNKNOWN:<pid>` / `PROCESS_IDENTITY_OBSERVED_UNKNOWN:<pid>` |
| PID 枚举不可解析 | False | `PROCESS_PID_ENUM_UNKNOWN` |

需要原因码的调用方直接使用 `process_identity_report()`；严格布尔便捷入口只返回其 `ok`，不把 UNKNOWN 当作匹配。

### 向后兼容

- `home_isolation.py` 未修改。现有 `process_identity_confirmed(spec, start, output, pids)` 仍执行原来的 `set(expected).issubset(actual)`。
- 只有显式传入任一身份表才启用三要素模式；缺失另一张表会失败关闭。
- 原 Sandboxie 90 项测试全过，其中旧 PID 子集、缺 PID 和空预期三项结果保持原样。

## 清单与边界

`REAL_MACHINE_CHECKLIST_HOME.md` 只修改 §0.3 第 2 条为“**代码补证已实现、待真机复核**”，其余 241 行未改。`git diff` 已核对该文件仅一处单行替换。

当前 `home_isolation.launch()` 按任务兼容要求仍使用旧四参数调用；真实执行器尚未提供启动基线和当前观测，因此本交付只是三要素代码前提，不能据此宣称现有真机链路已完成完整身份验收。

未修改 `apply.py`、`home_isolation.py`、`gui.py`、`diagnostics.py`、DESIGN_V01–V04 或 agent-hub；未安装软件、未连接节点、未执行真实 Sandboxie/进程/浏览器/注册表/DNS 操作。

## 实际复现与结果

以下均从仓库根目录执行，使用合成数据；`USENV_DRY_RUN=1`、`USENV_PROBE_LIVE=0`：

```bash
python3 results/evidence/2026-12-20-doubao-home-proc-identity-selftest.py
python3 results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
python3 results/evidence/2026-12-20-doubao-home-proc-identity-verify.py
```

- 续编号专项 **[91]–[104]：14/14 PASS**；覆盖全匹配、PID 复用路径拒绝、超容差拒绝、容差内/边界通过、路径/时间/记录/枚举 UNKNOWN、旧调用兼容和严格入口失败关闭。
- 既有 Sandboxie **90/90 PASS**；与新增 14 项合计 104 项，由原套件和扩展套件分别实际执行。
- 外层事务及故障注入：**46/46 + 新增 19 = 65/65 PASS**。
- 既有十组回归：**10/10 PASS、FAIL 0，rc=0**。
- 交付核验：**22/22 PASS**，明确 `REAL_MACHINE_EXECUTED=False`、`REAL_PROCESS_QUERY_EXECUTED=False`、`WINDOWS_NATIVE_REPLAY=PENDING`、`DELIVERED=False`。
- 最终代码冻结后已重新执行上述专项、65 项矩阵和十组回归，全部通过。
- 仓库体检：**确定问题 0、工具限制 0**；59 项“需 Muse 判断”均为历史待评审、旧命名或示例路径等，其中本任务仅为正常的“待独立评审”。

## LF SHA-256

哈希按 `CRLF/CR → LF` 后计算，行数按 LF 文本行计：

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `us-env/us_env/sandboxie_backend.py` | 703 | `6ae64c993b1f7c4890599d579ac8e550b9bb033d5afd91d385d31d3b420cd7fd` |
| `us-env/REAL_MACHINE_CHECKLIST_HOME.md` | 242 | `16e49f0f98bf9f87625aed85e2241a9657d69e410c482eacedc39131e0faf403` |
| `tasks/2026-12-20-doubao-home-proc-identity.md` | 46 | `d92068f9a30a091e0e3337e1e67da80b8b2930872cf95d0a38a2cb9fa742b84d` |
| `results/evidence/2026-12-20-doubao-home-proc-identity-selftest.py` | 100 | `741dc18e44891757edbce091c4298da7ebf1b2c77c13ff27bd5aad65ee0971da` |
| `results/evidence/2026-12-20-doubao-home-proc-identity-selftest.txt` | 16 | `b82cd739499299b12b8a045b5e09f4b84817e714b0618912f20b61d0a4beeca6` |
| `results/evidence/2026-12-20-doubao-home-proc-identity-matrix.txt` | 72 | `8042a6d95c6399a48d69b254c1690549061b7c61ac68016f252c9676f573794f` |
| `results/evidence/2026-12-20-doubao-home-proc-identity-regressions.txt` | 248 | `5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d` |
| `results/evidence/2026-12-20-doubao-home-proc-identity-verify.py` | 88 | `13b9c30a55532b6b4bfa1c4f569111f18031db6de47113ccee97b286df71b750` |
| `results/evidence/2026-12-20-doubao-home-proc-identity-verify.txt` | 27 | `b0cbd7e6b416f02455aedd084390bff78c961c95c065b9bd90452c4eba2b536c` |
| `results/2026-12-20-doubao-home-proc-identity.review.md` | 28 | `244c56d20b620603b4d8c946270d289e53d3307c57aae1b921a8f2844f0dd32d` |
| `results/INDEX.md` | 154 | `9d204f26b0ba638d772ad4bf991c236130d91a95d2d60df4ddd33a91d3191ebb` |
| `status.html` | 890 | `c244343951134dc5990c43d8de5c787b3187a3b51c4eab8ca573e323087b23b7` |

保护文件 LF SHA-256 与修改前一致：

- `apply.py`：`45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6`
- `home_isolation.py`：`367e403524e7713c3fb2edbc7f092a8787ad003567439c5d4ea660cf9cf7af2b`
- `gui.py`：`4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b`
- `diagnostics.py`：`05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6`
- `DESIGN_V04_HOME_ISOLATION.md`：`9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6`

## 待独立方复核

1. 在 Windows 11 原生离线环境重跑 14 项专项、22 项核验器、65 项矩阵及十组回归，核对退出码和本文件 LF 哈希。
2. 复核旧四参数调用语义未变，以及严格模式所有 UNKNOWN 都有原因码。
3. 本任务不包含真实进程证据；真机完整身份仍需由老大按清单在受控环境人工执行，不能用本 Linux/合成数据结果替代。
