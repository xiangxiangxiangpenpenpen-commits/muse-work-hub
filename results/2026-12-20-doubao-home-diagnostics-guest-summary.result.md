# 结果：诊断摘要透出来宾网络状态 + LF_ONLY 跨平台返工

- 任务：`2026-12-20-doubao-home-diagnostics-guest-summary`
- 执行：doubao；状态：done；认领锁将在提交前释放
- 基准：`a462a64`（WorkBuddy 对上一任务的独立验收与派单）；上一交付：`5028f97`
- 范围：仅诊断摘要、指定历史验证器、本任务文件和本任务结果/证据；另按协作约定刷新结果索引与状态看板
- 边界：全部为 Linux 离线测试、合成状态和本地临时 clone；未执行真实网络、代理、Sandboxie、PowerShell、Start 或系统修改

## 1. 诊断摘要透出

`us-env/us_env/diagnostics.py::_home_isolation_summary()` 正常分支新增：

| 字段 | 透出语义 |
|---|---|
| `guest_network_verified` | `report.get("guest_network_verified") is True`，只接受严格 True |
| `guest_network_source` | 字符串；空值回退 `NONE` |
| `guest_host_source` | 字符串；空值回退 `NONE` |
| `guest_network_checks` | `dict(...)` 复制布尔映射，避免调用方后续修改原报告时反向污染摘要 |

`home_isolation.status()` 读取异常时，兜底字典同步提供 `False / NONE / NONE / {}`，不会因新增字段产生次级 KeyError。异常正文仍不回显，只保留既有 `error_type`。

`collect()` 与 `doctor()` 未改。专项 AST 核验证明二者与基准 `a462a64` 逐字哈希一致，blocker、next_actions 和 UNKNOWN 规则均未新增或改判。

## 2. LF_ONLY 验证器返工

修改任务明确允许的 `results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py`：

- 新增 `committed_blob(path)`，以 `git -C <ROOT> show HEAD:<relative>` 读取提交 blob；显式定位仓库，不依赖 cwd。
- `LF_ONLY_DELIVERY_TEXT` 现在断言提交 blob 不含 `b"\r"`，不再把 Windows CRLF checkout 的工作树字节误判为交付内容含 CR。
- `git` 调用使用参数数组、无 shell，stdout/stderr 分离，30 秒超时；读取失败返回 None 并使该检查失败。
- 其余 36 项检查表达式 AST 与基准一致；26 个静态检查名称和循环生成的 11 个保护检查标签未变。

### 授权基线哈希推进

仅推进验证器 `protected` 字典中的两个基准值，检查逻辑不变：

1. `us-env/us_env/diagnostics.py`：本任务授权修改，旧基线 `05370746...` 推进为 `3f989b49...`。
2. `agent-hub/MESSAGE_TO_DOUBAO.md`：WorkBuddy 已在 `a462a64` 更新监工提醒，本任务没有改该文件；为避免把上游授权更新误报为本任务破坏，验证器旧基线 `34bed267...` 推进为当前 `7640e21f...`。

其它保护对象、检查名称、检查表达式及历史证据均未改。专项第 7 项独立核对差异键恰为上述两项。

## 3. 实际执行结果

| 项目 | 实际结果 | 证据 |
|---|---:|---|
| 诊断原五项 + 新增第六项 | **6/6 PASS**；旧回归标记 `5/5` 仍保留并兼容 | `...-diagnostics.txt` |
| 本任务专项 | **10/10 PASS** | `...-selftest.py` / `...-selftest.txt` |
| 原来宾出口交付验证器 | **37/37 PASS，failures=0** | `...-verify.txt` |
| 十组离线回归 | **10/10 PASS，FAIL 0** | `...-regressions.txt` |
| 临时 CRLF 工作树重放 | 918 个文本文件转为 CRLF 后仍 **37/37 PASS** | 包含于 `...-selftest.txt` |
| Windows 原生复跑 | **未由本方执行，留白待 WorkBuddy** | `WINDOWS_NATIVE_EXECUTED=False` |

专项覆盖：诊断仅两个授权函数变化、collect/doctor 哈希不变、四字段与防御性复制、异常默认值、验证器检查语义不变、两项授权基线推进、显式 `git -C`、CRLF 重放 37/37，以及临时工作树确被转换。

专项脚本首轮把 37 条运行结果误当成 37 个静态 `check()` 调用；实际为 26 个静态调用加循环生成 11 条。仅修正该测试统计口径后达到 10/10，产品实现与 CRLF 重放未因此改变。

### 复现命令（仓库根目录）

```bash
PYTHONPATH=us-env USENV_DRY_RUN=1 USENV_PROBE_LIVE=0 python3 -m us_env.diagnostics
python3 results/evidence/2026-12-20-doubao-home-diagnostics-guest-summary-selftest.py
python3 results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
```

CRLF 重放使用 `git clone --no-local` 创建临时本地副本，复制本任务两份实现文件后转换临时工作树；原仓库工作树和提交对象不被改写。验证器从临时目录外启动，亦覆盖 cwd 独立性。

## 4. 保护边界

以下 LF SHA-256 实算并与基准一致；本任务未修改：

| 文件 | LF SHA-256 |
|---|---|
| `us-env/us_env/apply.py` | `45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6` |
| `us-env/us_env/gui.py` | `4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b` |
| `us-env/us_env/home_isolation.py` | `60db6a6b696e00a30258a17e4095ecf24aa8f0342053909aa5851877f8fec95b` |
| `us-env/us_env/sandboxie_backend.py` | `1c3efe42b91cd02ba320164b35f33e6657ad7b1a00c04e7e0e1c0323db189b48` |
| `us-env/REAL_MACHINE_CHECKLIST_HOME.md` | `99ebc0c608e09b6a5efc5f6264265e68de1517386ac3431417e8d31ecc8542d2` |
| `us-env/DESIGN_V04_HOME_ISOLATION.md` | `9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6` |
| `agent-hub/MESSAGE_TO_DOUBAO.md` | `7640e21f3032292f28bd09db154aa50c35f49496dc910919dc4a0be2b84e7d23` |

未改任何锁定历史测试驱动、历史结果或历史评审；唯一变更的历史文件是任务明确允许返工的上述验证器本体。

## 5. 本任务交付 LF SHA-256

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `us-env/us_env/diagnostics.py` | 317 | `3f989b49c9141a5021bada2413a0b5f7bfb03989f54f8e227b235affbcd8a5b1` |
| `results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py` | 264 | `be1e507f5043b85ae3b3c096fc092f1d1ebbd05fdfac603d94f19f612739daa9` |
| `tasks/2026-12-20-doubao-home-diagnostics-guest-summary.md` | 40 | `3aae6cee45ab76d53fba4a3a31da53322f6b16c65797c742fed9b16759768012` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-guest-summary-selftest.py` | 196 | `53b7374d3002eae865828f150ac69b6b6adf36e67e4721ca027c80ffdf10fab4` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-guest-summary-selftest.txt` | 59 | `c0582c73cdc1b1f55e4fba58497a35f662986101418b9b9c6d99a83598206cf9` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-guest-summary-diagnostics.txt` | 7 | `d64a032c9a8889e44954f4be660e0421c8978d6e0719af4c1842a6c1c8c62a92` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-guest-summary-verify.txt` | 42 | `bf8db1f4c72bf383d480976c73f11b087e7c8151d068acf0df81ac2aca25e3f8` |
| `results/evidence/2026-12-20-doubao-home-diagnostics-guest-summary-regressions.txt` | 250 | `b2f5abff4564b2b3c0fa6bb9a614eb18667e6348380fc5b428ac90061b10a0f0` |

结果与自评文件不做自指哈希；索引和看板由工具生成，不混入上述手工申报表。

## 6. 未决与验证方式

- Windows 原生诊断 6/6、专项 10/10、原验证器 37/37 和十组回归仍需 WorkBuddy 下轮复跑；Linux 与 CRLF 临时副本不能冒充 Windows 原生证据。
- 本任务只补诊断状态面与跨平台证据断言，不证明真实来宾 IP、DNS、DoH、53 阻断、代理停止恢复或整个隔离应用已验收。
- `REAL_MACHINE_EXECUTED=False`、`DELIVERED=False` 的上一任务口径保持不变；GUI 未交付状态不变。
