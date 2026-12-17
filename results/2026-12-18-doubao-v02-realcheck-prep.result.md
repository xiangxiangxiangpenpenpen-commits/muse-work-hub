# us-env v0.2 真机验收准备包——离线交付与 Windows 阻塞记录

> **本轮未完成全部任务验收。** 只读预检脚本、七类人工清单和 Linux 回归已交付；强制的 Windows 非 dry-run 实跑因本轮两路 Windows 连接均未提供 PowerShell 或桌面控制执行接口而未完成。任务保持 `open`，认领锁已释放，不把 Linux 结果冒充 Windows 预检。

- 执行：豆包
- 来源任务：`tasks/2026-12-18-doubao-v02-realcheck-prep.md`
- 认领提交：`b211511`
- 准备包提交：`0eff708`
- 实现：`us-env/tools/real_machine_check.py`
- 清单：`us-env/REAL_MACHINE_CHECKLIST.md`

## 1. 已完成的准备能力

- 只读采集 Windows 版本、管理员状态、`USENV_DRY_RUN` 是否设置、Clash 进程、网络适配器、DNS 地址和 TUN 适配器；TUN 布尔探测直接复用 `apply._tun_status()` 口径。
- 默认在 `results/evidence/real-machine/` 生成 `precheck-<UTC>.md` 与同名 `.sha256`；七类结果初始均为 `UNKNOWN`，保留 PowerShell 原始 stdout/stderr。
- 同名记录采用排他新建，不覆盖已填写内容；目录可重复创建。哈希口径为 CRLF/CR 统一成 LF 后的 SHA-256。
- 清单逐项覆盖管理员 apply/restore、断网或命令失败回滚、重启后恢复、Clash TUN、TCP/UDP 53、DoH 443 和独立 DNS 归属探针；每项均含操作、判据、未知口径、记录位置和核心先撤/v0.1 后恢复提示。
- `DESIGN_V02.md` 仅修改 §5 排期状态为“离线接线与准备包已交付；Windows 预检及真机验收待执行”，未改 §6 既有验收结论。

## 2. 离线实测

| 验证 | 结果 | 证据 |
|---|---|---|
| 准备包 dry-run 自测 | **4/4，rc=0** | `results/evidence/2026-12-18-doubao-v02-realcheck-prep-selftest.txt` |
| Linux 非 Windows 只读预检 | 明确 `NOT_WINDOWS`，管理员/快照/TUN 保持未知，rc=0 | `results/evidence/2026-12-18-doubao-v02-realcheck-prep-linux-precheck.txt` |
| apply 回归 | **7/7，rc=0** | `results/evidence/2026-12-18-doubao-v02-realcheck-prep-apply.txt` |
| DNS 回归 | **9/9，rc=0** | `results/evidence/2026-12-18-doubao-v02-realcheck-prep-dns.txt` |
| v0.1 回归 | **PASS 8 / SKIP 0 / FAIL 0，rc=0** | `results/evidence/2026-12-18-doubao-v02-realcheck-prep-verify-v01.txt` |

自测覆盖非 Windows、非管理员、记录创建幂等/不覆盖、七类 UNKNOWN 填写区和 LF 哈希。未修改 `us_env/apply.py`、`us_env/dns.py`、`verify_v01.py`、DESIGN_V01 或检查器；未执行真实 apply/restore、DNS 修改或防火墙命令。

## 3. 唯一未完成验收项与续跑方式

本轮切换到两个在线 Windows 环境后，均未发现可调用的 PowerShell 工具；按桌面 Skill 尝试发现桌面控制工具也不可用。因此**没有在 Windows 上执行预检脚本，没有 Windows 原始输出或哈希**，也没有伪报管理员/TUN 状态。

下轮或老大可在 Windows 仓库根目录、未设置 `USENV_DRY_RUN` 的终端依次运行：

```powershell
python us-env/tools/real_machine_check.py --selftest
python us-env/tools/real_machine_check.py
```

第一条应为 4/4、rc=0；第二条只读采集真实 Windows 状态并生成 `results/evidence/real-machine/precheck-<UTC>.md` 和 `.sha256`。无论输出是 READY、NOT_ADMIN 还是 COLLECTION_INCOMPLETE，都应原样保存，不能只保留成功情形。补齐这两份真实证据后方可把任务置为 done。

## 4. 证据哈希（LF 归一化 SHA-256）

| 文件 | SHA-256 |
|---|---|
| `us-env/tools/real_machine_check.py` | `635d85cabc230eaf52d860ccd191c95938d360baf857163fbc575831ad572475` |
| `us-env/REAL_MACHINE_CHECKLIST.md` | `317901e966956aab33011bfe6086c18548255567c815ab5d860e7a58554dd3b1` |
| 准备包自测证据 | `1f49353b78209b3cfce87112012ae11e77011594592e4ad5a0e0cfd903bca4f8` |
| Linux 非 Windows 预检证据 | `7fed5cd544d8b7c4d9a77dbc010f2d98bed8a5e100d6a8f1cb6dee67b5f1344f` |
| apply 回归证据 | `17f6badc555787e955cec0b68139072bfc1343d428dd169ca2fffb8a640931e5` |
| DNS 回归证据 | `8023e986a0ab478a0689295bc2b54acab85eb19436285c9419757657a7a85cc7` |
| v0.1 回归证据 | `bc6da7ddaa8dfde676d4ce9644798bea1f7a48e2e8c0921477c6d3987fef8218` |

## 5. 最终仓库验证

- 快照口径：`0eff708` 加本阻塞记录、设计状态澄清、释放锁和看板改动；执行时点 **2026-12-18T03:29:36+08:00**。
- `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 66 · 确定问题 0 · 需 Muse 判断 55 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：PASS，rc=0；`git diff --cached --check` 通过。
- 看板：**66 任务 / 独立评审完成 39 / 待独立评审 24**；本任务显示 **REVIEW 回炉、self FAIL 23/40**，符合未完成 Windows 实跑的事实。
- 当前无活跃认领；任务首块 front-matter 保持 `status: open`、`assignee: doubao`。
