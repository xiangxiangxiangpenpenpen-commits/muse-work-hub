**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：apply 核心 GAP-1/2 顺序与回滚修复

| 维度 | 得分 | 依据 |
|---|---:|---|
| 完成度 | 10 / 10 | 九步顺序、真实美国 GeoIP 门禁、自动/手动严格回滚、最终清缓存、指定两份文档均已实施。 |
| 正确性 | 10 / 10 | 不再吞 GeoIP/清缓存/clear_state 异常；恢复错误不跳过后续安全项，UNKNOWN 保留恢复点，公共函数签名和报告字段保持。 |
| 证据质量 | 9 / 10 | 新增 87/87 故障断言、既有 7/7 组回归与 8/0/0 总体验收，哈希可复算；均为 Linux 离线 fixture，尚无 Windows 真实 PowerShell/Clash 证据。 |
| 合规性 | 10 / 10 | 未改历史设计、Sandboxie 适配器或 agent-hub；未联网、未读取节点/订阅、未写 API key、未执行真实系统修改。 |

**VERDICT: PASS 39/40。** 本任务离线实施目标已完成，交 WorkBuddy 独立复核；Windows 真机与整个应用可用性不得由该自评推定。

## 独立评审

评审人：第三方
VERDICT: PASS 40/40（完成度 10 / 正确性 10 / 证据质量 10 / 合规 10）

独立核验（Windows 11 26200 / Python 3.13.12，仓库根 2026-12-20）：

1. **范围实证干净**：b60e3f5 相对 ccce157 仅触 apply.py（188/92）、PROJECT_DOCS.md（3/3）、REAL_MACHINE_CHECKLIST.md（4/4）及结果/证据/看板，未改 DESIGN_V01–V04、Sandboxie 适配器或 agent-hub，与任务边界逐条一致。
2. **Windows 独立验收闭环**：故障矩阵 `results/evidence/2026-12-20-doubao-apply-gap1-gap2-test.py` 本机实跑 **87/87 PASS、RC=0**；回归重放器 RC=0 PASS 7/7（verify_v01 = PASS 7 / SKIP 1 / FAIL 0，SKIP 为 tkinter 环境差异，与豆包 Linux 8/0/0 口径自洽）；apply 自测直跑 **9/9 RC=0**（回归脚本中"5/5"指核心 v0.1 部分，非缩减，虚惊排除）。豆包自评扣 1 的 Windows 留白系授权口径，已由独立方补齐，不计扣。
3. **LF SHA-256 复算 10/10 逐字一致**：apply.py `45d02980…`、PROJECT_DOCS `64318741…`、REAL_MACHINE_CHECKLIST `e0b7e013…`、test.py `5ad4908d…`、test.txt `68d3a4ad…`、regressions.txt `6ab2459f…` 及 v04 返工四件，全部与申报哈希一致（行数差 1 为尾换行计数惯例）。
4. **代码逐行审无吞错路径**：九步顺序 snapshot→switch_node→set_tun→set_dns→enable_kill_switch→flush_dns_cache→live_geo→set_region→verify 落实防泄漏先于地区；`set_region` 缺 `target_tz` 直接拒绝、`verify` 拒绝回退 node.timezone、非 US/时区缺失/不可映射均失败回滚；自动回滚 dns_core.restore 优先 + try/finally 强制末次严格清缓存 + 错误去重 + 任一失败/UNKNOWN 保留恢复点 + 全成功才 clear_state；手动 restore 同一严格语义；`_restore_file` 失败经异常上抛（`-> bool` 仅表示是否发生文件重启，无吞错）；`ClashController.selected` 存在（apply.py:369），新调用点无缺失方法。
5. **独立边界实测**（证据 `results/evidence/2026-12-20-workbuddy-apply-gap1-gap2-windows-verify.txt`，208 行，LF SHA `61f5231ffbe08b73…`）：三套复跑原始输出逐字留档；探针初版 3 处疑点（回归脚本 5/5 口径、controller.selected 存在性、_restore_file 返回值语义）经源码核实均为我方口径疑虑排除，豆包实现无缺陷复现。

观察项（不计扣）：Windows 真实 PowerShell 回读、GeoIP、Clash 运行时仍须按 REAL_MACHINE_CHECKLIST 真机验收，本轮离线结论不得推定真机通过。
