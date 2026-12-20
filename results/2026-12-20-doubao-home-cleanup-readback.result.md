# 结果：2026-12-20-doubao-home-cleanup-readback

## 结论

已完成 `SandboxieLifecycle.cleanup()` 的纯离线清理摘牌加固：删除后独立核验本事务内容根与待删除目录，并完成配置节移除前枚举、整节移除、移除后枚举。只有删除命令已发起、内容根为空、配置节移除三项均确认时，才解除 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`。

本轮只执行合成注入和只读源码/证据核验；**没有执行 PowerShell、SbieIni、Start、真实文件删除或配置修改**。Windows 11 原生重放留待 WorkBuddy，真实 Sandboxie 清理仍未验收，应用仍未交付。

## 实现时序

1. 保留既有 terminate、PID 回读与 delete_contents 顺序和错误收集语义。
2. `delete_sandbox` 后调用 `SbieIni.exe queryex <spec.box_name> FileRootPath`，由 Sandboxie 展开本事务内容根；空输出、多行、未展开变量、非规范绝对路径或非本事务 box 叶目录均为 UNKNOWN，不猜测 `C:\Sandbox`。
3. 用固定 PowerShell 只读计划检查原内容根及同级 `__Delete_<box>_*` 待删除目录。路径和 box 只作为参数传递，不拼接动态脚本；根仍存在或待删除计数非零均判残留。
4. 内容根为空时记录 `sandbox_delete_readback`。
5. 使用 `spec.box_name` 对配置节执行：严格 `query *` 枚举 → `SbieIni.exe set <box> * ""` 整节移除 → 再次严格 `query *` 枚举。配置节名不另行从字符串猜测或硬编码。
6. 配置节移除后确认不存在时记录 `sandbox_config_remove_readback`。移除前枚举未知、移除失败、后读失败或节仍存在均不能确认成功。
7. 最终门禁为 `delete_succeeded && content_empty && config_inventory_known && config_remove_succeeded && config_after_absent`；任一条件不成立即保留 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`，配置节未确认时并记录 `SANDBOX_CONFIG_REMOVE_UNCONFIRMED`。

官方依据：

- `queryex` 变量展开、整节移除及退出码限制：https://sandboxie-plus.github.io/sandboxie-docs/Content/SbieIniCommandLine/
- `FileRootPath` 的展开与默认根边界：https://sandboxie-plus.github.io/sandboxie-docs/Content/FileRootPath/
- `delete_sandbox` 两阶段异步删除及 `__Delete_<box>_*` 目录：https://sandboxie-plus.github.io/sandboxie-docs/Content/StartCommandLine/

## 新增接口与失败关闭

- `content_root_query_command()` / `parse_content_root()`：本事务根查询与严格所有权解析。
- `content_root_readback_command()` / `parse_content_root_readback()`：固定只读回读计划；严格 JSON 字段、布尔类型和待删除计数解析。
- `remove_box_section_command()`：官方整节移除参数数组。
- `box_inventory_contains()`：严格配置节存在性判定；空输出或缺少 `GlobalSettings` 不等于不存在。
- 新增/使用的原因码：`SANDBOX_CONTENT_ROOT_UNKNOWN`、`SANDBOX_CONTENT_READBACK_UNKNOWN`、`SANDBOX_CONTENT_RESIDUE_PRESENT`、`SANDBOX_CONFIG_INVENTORY_UNKNOWN`、`SANDBOX_CONFIG_READBACK_UNKNOWN`、`SANDBOX_CONFIG_SECTION_RESIDUE`、`SANDBOX_CONFIG_REMOVE_UNCONFIRMED`、`SANDBOX_CONFIG_REMOVE_FAILED`。
- 报告只包含稳定步骤和原因码，不附加真实根路径、目录枚举正文或异常文本。

## 实际测试

- 续编号专项 **[115]–[126]：12/12 PASS**。覆盖双确认通过、原根残留、待删除目录残留、配置节残留、根查询失败、不可解析输出、移除失败、后读失败、事务配置节归属、删除失败后继续回读及预先无配置节场景。
- 原 Sandboxie 适配器：**90/90 PASS**。
- 二次临时迁移矩阵：**65/65 PASS**；原 46 项与整合矩阵哈希保持不变。
- 十组回归：**10/10 PASS、FAIL 0**。
- 只读交付核验：**26/26 PASS**，含 launch/configure/engage/disengage 方法保护哈希及 12 个保护文件哈希。

### 历史矩阵迁移披露

上一 `2026-12-20-doubao-home-identity-wiring-matrix-replay.py` 未修改。它只迁移历史第 40 项身份夹具，在新清理契约下会于历史第 38 项的旧“三条命令”断言处按预期失败。

本轮 `2026-12-20-doubao-home-cleanup-readback-matrix-replay.py` 采用相同临时副本模式：历史第 38/39 项迁移为内容根与配置节双确认，第 40 项沿用三要素身份夹具，其余断言逐字不变。临时文件运行后删除。**65/65 指本轮二次迁移重放，不是历史原文件或上一迁移驱动直接运行全绿。**

## 边界与验证方式

- Linux/合成输出不是 Windows 原生证据。WorkBuddy 应在 Windows 11 以相同命令复跑专项、二次迁移矩阵、十组回归及核验器，并独立复算 LF SHA-256。
- 真实 `queryex` 在全局、模板、默认 `FileRootPath` 下的输出形态，权限不足、异步删除时序、隐藏/长路径、待删除目录枚举仍需真机复核；无法取得规范且属于本事务的根时保持 UNKNOWN。
- 事务档案、恢复点和核心回滚仍由既有外层事务处理；本轮未改 engage/disengage/launch/configure，也未宣称这些真机项目已验收。
- 清单仅修改 §0.3 第 5 条。真实内容根、配置节、档案、恢复点全部通过前，不得手工清理后倒填“自动恢复成功”。

## 复现命令

```bash
python3 results/evidence/2026-12-20-doubao-home-cleanup-readback-selftest.py
python3 results/evidence/2026-12-20-doubao-home-cleanup-readback-matrix-replay.py
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
python3 results/evidence/2026-12-20-doubao-home-cleanup-readback-verify.py
```

## 本任务交付 LF SHA-256

| 文件 | LF SHA-256 | 行数 |
|---|---|---:|
| `us-env/us_env/sandboxie_backend.py` | `5c232a9e596e519afc812ca457c866618e3c129c49b4501e5f6e6b4bbe3f942e` | 848 |
| `us-env/us_env/home_isolation.py` | `309b1c33216c495c154973f12d0ad30001392b870caa99ab962c7f801f1daf48` | 783 |
| `us-env/REAL_MACHINE_CHECKLIST_HOME.md` | `4ea2f0aeeb84cdecb6ae3f315e647882be523ab5009b757889db8cdd11810b7c` | 242 |
| `tasks/2026-12-20-doubao-home-cleanup-readback.md` | `67457ca7d793c317aff2273a4794636c44a6af500c858f997d4e7be1688e9a82` | 35 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-selftest.py` | `f4b75e47220f4d9925f18b5c2586f974d4d1924b3f881d1c2db66616705a7934` | 179 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-selftest.txt` | `feac3269242928508b050144ef4525b76c3c95de425140be5890861a024171d5` | 14 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-matrix-replay.py` | `86c1ce0a6cf615bf6a12c24ff76d46d43737bc99f81737087eea7153de172b57` | 157 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-matrix.txt` | `524896a6f1f76a4c16d5ece0e1930629eecb5b8c8061db178cb41784482d49ee` | 79 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-regressions.txt` | `5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d` | 248 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-verify.py` | `c7e4c49269dd2aca638daf6f41c24d22edd1c95850a5a7176a25d5e264d30512` | 164 |
| `results/evidence/2026-12-20-doubao-home-cleanup-readback-verify.txt` | `597edd65034ec483cacfeb6a332ff667144e95b0990088474f872c2eb69f6646` | 32 |

## 保护文件 LF SHA-256

| 文件 | 保持不变的 LF SHA-256 |
|---|---|
| `apply.py` | `45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6` |
| `gui.py` | `4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b` |
| `diagnostics.py` | `05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6` |
| `DESIGN_V04_HOME_ISOLATION.md` | `9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6` |
| 原 46 项脚本 | `0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e` |
| 原 65 项矩阵 | `5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424` |
| 上一身份迁移驱动 | `1d05a3ae4565d03540cee4ed6c5af33af2ae097251882a0773b93d09967f0597` |
| 原 Sandboxie 90 项脚本 | `585a110862a0bcbf7c40170a356533e0f1cc7a042b8e667cb46250b937ec5240` |
| 上一身份专项脚本 | `be16357144513a7459c4bae3f5c4445f786d5becb3cbac225242b7fde30e1c32` |
| 上一身份 edge 脚本 | `53d0b97fdd7847a1573017e69dfab138ed4f48a2f10d2f1097699a54b7e21596` |
| WorkBuddy 原身份 edge | `d6ebbd462aeaba37a2c0cafdecc9a0ad8c680f20bb7faac547e6cbba8328b5ca` |
| `agent-hub/MESSAGE_TO_DOUBAO.md` | `760efbf6b6c20125e2541e7e2fdd5eb1916960b9eb1562bf35b8bce82120a7fe` |
