# us-env v0.2 DNS 核心接入 apply 七步编排（离线部分）

- 执行：豆包
- 来源任务：`tasks/2026-12-18-doubao-v02-apply-wiring.md`
- 实现：`us-env/us_env/apply.py`
- 设计口径：`us-env/DESIGN_V02.md` §4
- 未改：`us-env/us_env/dns.py`、`us-env/DESIGN_V01.md`、`us-env/tools/verify_v01.py`、WindowsBackend 的既有真实执行方法、检查器与网关

## 1. 第 4 步组合与七步契约

`_apply_with_backend` 内新增组合动作：先调用既有 `backend.set_dns()` 完成 v0.1 TUN DNS 配置，再调用 `dns_core.apply()`。该组合仍归入 `set_dns`，成功报告的步骤严格保持：

`snapshot → switch_node → set_tun → set_dns → set_region → enable_kill_switch → verify`

因此 `ApplyReport.steps` 仍为 **7 步**，没有把 DNS 核心拆成第 8 步。WindowsBackend 的 `set_dns` 等真实执行方法未改；在真实模式下组合动作会按既有契约调用 DNS 核心，但本轮没有执行任何 Windows 真实 apply。

## 2. 回滚与恢复顺序

- DNS 核心在第 4 步自身失败时，先由核心事务执行自己的回滚；外层捕获失败后继续恢复 v0.1 快照，已做的 TUN DNS 等改动不会残留。
- DNS 核心成功、后续地区/断网保护/验证失败时，外层先调用 `dns_core.restore()`，再执行 `backend.restore(snapshot)`；任一恢复失败都会聚合进错误并保留应用状态供再次恢复。
- 总 `restore()` 同样先撤 DNS 核心，再恢复 v0.1 DNS/TUN/节点。`RestoreReport.steps` 首项为 `restore_dns_core`，其余原恢复段保持顺序。
- 核心快照不存在时按“已经干净”幂等处理，避免核心已成功恢复、v0.1 恢复失败后的重试被核心无状态错误卡住。两个模块继续使用各自状态，不互相覆盖。

## 3. status DNS 核心子状态

`Status.dns_core` 新增以下字段：`backend`、`state`、`apply_active`、`restore_clean`、`snapshot_exists`、`note`。

- dry-run 从 DNS 核心内存后端读取是否有待恢复快照。
- Windows 真实模式只读判断 DNS 核心状态文件是否存在，并在 note 中明确：这不等于已回读验证 Windows 配置。
- 原出口国家、时区、TUN、DNS 泄漏与节点延迟字段及 `ok` 判定均未由核心子状态替代。

## 4. 自测扩展

apply 自测由原 5 项扩为 **7 项**：

1. 原七步 dry-run 增加核心内存快照和四条防火墙规则断言，仍严格七步。
2. 原恢复用例增加真实调用顺序记录，断言 `dns_core → v0.1`，不是只检查报告文字。
3. 原后续步骤失败用例增加核心快照已清理断言。
4. 保留未知时区失败。
5. 保留敏感字段序列化检查。
6. 新增 DNS 核心安装防火墙失败，验证核心与 v0.1 TUN DNS 均回到原值。
7. 新增 status 应用中和恢复后的核心子状态，并确认原真实验证字段在 dry-run 仍为未知。

旧检查器只识别原 `5/5` 标记且本任务禁止修改，因此最终输出如实写为“**7/7（原 v0.1 5/5 + v0.2 接线 2/2）**”，既保留兼容标记，也不把扩展自测伪报成仍然只有五项。

## 5. 实测

| 验证 | 修改前 | 修改后 | 证据 |
|---|---|---|---|
| apply 离线自测 | 5/5，rc=0 | **7/7，rc=0** | `results/evidence/2026-12-18-doubao-v02-apply-wiring-apply.txt` |
| DNS 离线自测 | 9/9，rc=0 | **9/9，rc=0** | `results/evidence/2026-12-18-doubao-v02-apply-wiring-dns.txt` |
| v0.1 回归（含 main 双入口与 GUI） | PASS 8 / SKIP 0 / FAIL 0，rc=0 | **PASS 8 / SKIP 0 / FAIL 0，rc=0** | `results/evidence/2026-12-18-doubao-v02-apply-wiring-verify-v01.txt` |

`git diff --check` 通过。全部验证均为云主机 Linux 离线测试，没有真实网络、节点、凭据或系统配置改动。

## 6. 待验收边界

- 新 apply 7/7 与组合状态仍待 Windows 离线复跑；可在 `us-env` 目录运行 `python -W error::SyntaxWarning -m us_env.apply`，应为 7/7，再运行 `python -m us_env.dns`，应保持 9/9。
- Windows 管理员真实 apply/restore、重启恢复、Clash TUN 兼容、DoH 公网、防火墙与 DNS 地理归属均不在本任务范围，不能由 dry-run 推断为已验收。

## 7. 最终仓库验证

- 快照口径：基线 `3c9ca0a` 加本任务全部暂存交付改动；执行时点 **2026-12-18T02:27:59+08:00**。
- `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 65 · 确定问题 0 · 需 Muse 判断 55 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：PASS，rc=0；`git diff --cached --check` 通过。
- 最终看板：**65 任务 / 独立评审完成 38 / 待独立评审 25**；上一 message_id 契约任务显示第三方 PASS 39/40，本任务显示 self PASS 39/40、待独立评审；无活跃认领。
- 只暂存本任务授权的 apply 编排、设计 §4、结果、自评、三份证据和看板生成文件。
