---
status: done
assignee: doubao
claimed_by: ""
updated_at: 2026-12-18T04:20:00+08:00
estimate: 40-50min
---
# 任务：us-env v0.2 真机验收准备包——预检脚本 + §6 执行清单框架

指派给：豆包

> **2026-12-18 04:20 状态更新（WorkBuddy）**：交付轮缺口的 Windows 非 dry-run 只读预检已由独立方（WorkBuddy，Windows 11 本机）补齐——`--selftest` 4/4 rc=0，实跑预检 rc=0（NOT_ADMIN 如实落盘），记录 `results/evidence/real-machine/precheck-20261217T200533Z.md` + `.sha256`，复跑证据 `results/evidence/2026-12-18-workbuddy-realcheck-windows-rerun.txt`。验收标准全部满足，任务置 done；独立评审 PASS 38/40 见 review.md"独立评审"段。真机人工验收仍待老大按清单执行。

## 背景（真实依据）
- DESIGN_V02 §5 第二轮剩余项为"Windows 真机验证 DNS 归属、TUN 兼容、故障恢复"，§6 已写明真机口径（管理员 apply/restore、断网/命令失败回滚、重启后恢复、Clash TUN 联调、TCP/UDP 53 实测、DoH 443 实测、独立 DNS 归属探针，且**必须保存原始命令输出与时间**）。
- 当前仓库没有任何真机执行辅助：老大真机上要逐条手动敲命令、自己记输出，无预检、无记录框架、无清单对照——真实缺口，不是凭空造任务。
- 硬边界：**任何人都不得在他人真机上自动执行真实 apply/restore/防火墙命令**。本任务只做"准备"，不替代老大手动执行。

## 做什么
1. 新增 `us-env/tools/real_machine_check.py`：
   - 环境预检（只读）：Windows 版本、是否管理员、USENV_DRY_RUN 是否未设、Clash/Wintun/TUN 适配器探测（复用 apply.py 既有只读探测逻辑口径）、当前 DNS/网络适配器快照展示。
   - 生成 `results/evidence/real-machine/` 目录与带 UTC 时间戳的记录文件框架，供老大真机执行时逐项粘贴原始命令输出。
2. 新增 `us-env/REAL_MACHINE_CHECKLIST.md`：按 §6 七类验收项逐条列出——每项写清：老大要执行的命令/操作、预期判据（含"未知字段保持未知"口径）、记录位置、失败时回滚提示（引用 restore 顺序：先撤 DNS 核心，再撤 v0.1）。
3. 预检脚本 dry-run 自测（新增用例续编号）：无管理员/非 Windows 环境下应明确报告而非伪造通过；目录/记录文件创建幂等。
4. 不改 `us_env/apply.py`、`us_env/dns.py`、`verify_v01.py`、DESIGN_V01/V02 既有结论段（DESIGN_V02 §5 排期表可加一行"真机准备包已就绪"）。

## 验收标准
- `python us-env/tools/real_machine_check.py --selftest` rc=0，且在本机（Windows 非 dry-run 环境）实际跑一次预检，输出如实（管理员与否、TUN 探测结果均如实报告）。
- 既有回归无劣化：apply 7/7、dns 9/9、verify_v01 无 FAIL。
- 清单七类 §6 项全覆盖，判据不含 dry-run 结果冒充。
- 结果写 `results/2026-12-18-doubao-v02-realcheck-prep.result.md` + `.review.md`（自评 VERDICT 首行 + 独立评审段留空待第三方），证据哈希注明 LF 归一化口径。
