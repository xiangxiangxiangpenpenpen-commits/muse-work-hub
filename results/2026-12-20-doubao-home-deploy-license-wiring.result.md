# 结果：GUI 部署许可记录接线

任务：`2026-12-20-doubao-home-deploy-license-wiring`  
执行：doubao  
状态：离线实现、测试与交付完成；Windows 原生重放待 WorkBuddy，真机许可与 Sandboxie 操作未执行。

## 1. 交付结论

已打通“老大按真机清单 §1 在本地状态目录填写部署记录 → GUI 读取并复用既有契约校验 → 仅有效记录传入 `home_isolation.engage()`”的链路。

文件缺失、损坏 JSON、unknown tier、缺 `evidence_url` 或其他校验失败时，GUI **不传 `deployment_record`**，由既有 Sandboxie 预检继续保持 `LICENSE_UNKNOWN` 失败关闭；GUI 同时给出指向 `REAL_MACHINE_CHECKLIST_HOME.md §1` 的日志、报告与错误弹窗提示。未伪造许可、未增加绕过入口。

## 2. 实现内容

### 2.1 本地路径与统一校验

- 默认路径：`%LOCALAPPDATA%\UsEnv\home_deployment_record.json`。
- 设置 `USENV_STATE_DIR` 时：`$USENV_STATE_DIR/home_deployment_record.json`。
- `diagnostics.home_deployment_record_path()` 只计算路径，不创建目录或文件。
- `diagnostics.read_home_deployment_record()` 只读 JSON，并直接复用 `sandboxie_backend._validate_record`，确保六字段、版本格式、许可确认与官方证据 URL 规则不分裂。
- `gui.Backend.home_engage()` 只在状态为 `valid` 时构造 `deployment_record=` 参数；其余情况空调用 `engage(node)`，保留原有预检失败关闭和整体回滚语义。

### 2.2 状态、提示与脱敏

诊断新增 `home_deployment_record` 摘要，仅含：

- `status`：`missing`（不存在）、`present`（存在但损坏/不可读/校验失败）、`valid`（校验通过）。
- `valid`：布尔值。
- `reason`：固定原因码。

摘要、GUI 报告和日志均不包含 `license_tier`、build、Sandboxie 版本或 `evidence_url`。无效记录报告的 `operator_hint` 会进入既有错误弹窗，明确指向清单 §1。

### 2.3 样例与本地文件隔离

- 新增 `sample-config/home_deployment_record.sample.json`：字段与 `_RECORD_KEYS` 完全一致，build/版本/官方 URL 展示正确格式；故意保留 `license_tier=unknown`、`license_verified=false`，所以样例本身不能放行。
- 新增 `sample-config/HOME_DEPLOYMENT_RECORD.md`：逐字段说明本地填写契约和 build/版本二次匹配。
- `.gitignore` 增加精确文件名 `home_deployment_record.json`；`.sample.json` 不被该规则忽略。

## 3. 自测覆盖与实际结果

GUI 自测在原有 1–9 项后续编 10–16，保留旧 `9/9` 输出标识，同时新增扩展 `7/7`、累计 `16/16`：

| 项 | 覆盖 | 实际结果 |
| --- | --- | --- |
| 10 | 有效记录读取、逐值透传、报告不含许可内容 | PASS |
| 11 | 文件缺失，不传记录，保留 `LICENSE_UNKNOWN`，提示清单 §1 | PASS |
| 12 | 损坏 JSON，状态 `present`，失败关闭且不回显异常正文/路径 | PASS |
| 13 | unknown tier 校验失败，不伪造放行 | PASS |
| 14 | 缺 `evidence_url` 校验失败，不传记录 | PASS |
| 15 | 诊断 valid/missing 摘要及固定原因码、脱敏和下一步提示 | PASS |
| 16 | 样例六字段/不可直接放行、本地文件忽略、三处未交付标注 | PASS |

实际执行：

- GUI 原 9 项 + 新 7 项：**16/16 PASS，rc=0**。
- 交付结构/样例/脱敏/未交付标注/保护哈希核验：**21/21 PASS，rc=0**。
- 既有家庭版外层事务：**46/46 PASS，rc=0**。
- 既有十组回归：**10/10 PASS、FAIL 0，rc=0**；包括 Sandboxie 合成 inspector 90/90、main v0.3 26/26、GUI 6/6、GUI v0.3 原 9/9、自动时区门禁 4/4、诊断 5/5 等旧口径。
- 仓库体检：**确定问题 0、工具限制 0**；59 项“需 Muse 判断”均为历史待评审、旧命名或示例路径等，其中本任务仅为正常的“待独立评审”。
- `home_isolation.py`、`sandboxie_backend.py`、`apply.py`、DESIGN_V04、真机清单与 agent-hub 的 LF 哈希均与修改前一致。

## 4. 复现命令

在仓库根目录执行：

```bash
PYTHONPATH=us-env USENV_DRY_RUN=1 python3 -m us_env.gui --selftest-home-deploy
PYTHONPATH=us-env USENV_DRY_RUN=1 python3 -m us_env.gui --selftest-v03-gui
USENV_DRY_RUN=1 python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.py
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
python3 results/evidence/2026-12-20-doubao-home-deploy-license-wiring-verify.py
```

专项自测使用临时目录和合成 `engage`，其中 `offline-test-only` 是测试夹具，不是许可层级或真实许可证明；测试结束恢复模块函数与环境变量，临时文件自动删除。

## 5. 边界与后续验证

- 本轮仅 Linux 离线测试；Windows 11 原生重放由 WorkBuddy 下轮补齐，当前标记 `WINDOWS_NATIVE_REPLAY=PENDING`。
- 未读取或写入真实许可，未安装 Sandboxie，未连接节点，未启动/终止/删除真实沙箱，未修改浏览器、注册表、DNS、TUN、防火墙或系统地区。
- 有效记录只越过“记录缺失”这一道门禁；真实预检仍须核对本机 build、Sandboxie 版本、签名、服务、浏览器等，任一不满足仍失败关闭。
- GUI LabelFrame、初始状态变量和成功对话框三处“未交付”文本原样保留；本任务不摘牌，也不代表整个应用已可正式使用。
- 来宾出口/DNS 在线校验、进程映像路径/StartTime 和异步删除内容根独立回读仍是后续真机/实现门禁，不在本任务授权范围内。

## 6. LF SHA-256

计算方式：CRLF/CR 归一化为 LF 后，对字节计算 SHA-256。

| 文件 | 行数 | SHA-256 |
| --- | ---: | --- |
| `us-env/us_env/gui.py` | 1585 | `4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b` |
| `us-env/us_env/diagnostics.py` | 278 | `05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6` |
| `us-env/sample-config/home_deployment_record.sample.json` | 8 | `2f6ffa04db7893c70fadffbb690d74156bc5f86cb3b18d9f7a0d42dfdabda64c` |
| `us-env/sample-config/HOME_DEPLOYMENT_RECORD.md` | 36 | `fc478897507f6bd7e48cbef69a3a367a27fac4bc1fbca4e7a8c936735d8d6841` |
| `.gitignore` | 14 | `bc03b8400f757ca51adb68547f5075dca013b577a81dfa923f25a4012fb21dcf` |
| `tasks/2026-12-20-doubao-home-deploy-license-wiring.md` | 45 | `104c473082d2f3c4a83a9f4a93458e1048ba4018d2816ade5a5c5c297803f11c` |
| `results/evidence/2026-12-20-doubao-home-deploy-license-wiring-selftest.txt` | 20 | `e773e319ff5318130e2c91ddd602b458b5da742521682baac92837231c2bbf3a` |
| `results/evidence/2026-12-20-doubao-home-deploy-license-wiring-regressions.txt` | 248 | `5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d` |
| `results/evidence/2026-12-20-doubao-home-deploy-license-wiring-orchestration.txt` | 48 | `06e31f21e972fd84a6d459621d2f10ed0dfa474e2c978c8abfd32f1c7cbbba9b` |
| `results/evidence/2026-12-20-doubao-home-deploy-license-wiring-verify.py` | 102 | `d56aaf01d274200185427982c8a646fa5c32f96f8f12eb23e7135afb5d1d6481` |
| `results/evidence/2026-12-20-doubao-home-deploy-license-wiring-verify.txt` | 23 | `918b43839607de93cd3810c2685a16eeec05deaf21259e9638330d254111e76b` |
| `results/2026-12-20-doubao-home-deploy-license-wiring.review.md` | 28 | `f12c5a59cca6b0e161138d5763546b8d96858078b60d9f6d50fe63e7d01739b5` |
| `results/INDEX.md` | 153 | `b2ab72216fbd39b53772b09573970f26395f222583ba336d45229f9aa7243213` |
| `status.html` | 884 | `542748f77d31fa0fa5121f0be7e8a32a2c842d49ce549cebfbc347231d32a898` |
