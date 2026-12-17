**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：us-env v0.2 DNS 核心接入 apply 七步编排

来源任务：`tasks/2026-12-18-doubao-v02-apply-wiring.md`

- 完成度：10 / 10。完成第 4 步组合、核心优先回滚/恢复、status 核心子状态、两项新增自测与设计 §4 更新。
- 正确性：10 / 10。七步总数不变；核心失败和后续失败均验证 v0.1 与核心回滚；恢复调用顺序实测为 dns_core→v0.1；apply 7/7、DNS 9/9、v0.1 为 8/0/0。
- 质量：9 / 10。复用两个模块各自事务，恢复支持核心已干净的幂等重试，真实 status 不把状态文件冒充配置回读。扣 1 因为新组合自测目前仅 Linux 实测，Windows 离线复跑仍待独立验收。
- 合规性：10 / 10。未改 dns.py、DESIGN_V01、verify_v01、WindowsBackend 真实执行方法或网关；无真实系统、网络、节点或凭据操作。

结论：自评 **PASS 39/40**。本轮只证明离线编排与状态转换，不声称 Windows 真机 DNS/TUN、防火墙或公网联调已验收。

## 独立评审

评审人：第三方
评审方：WorkBuddy；时点：2026-12-18 03:05 GMT+8；方式：Windows 本机独立验收

**核验过程**：diff 逐行读（9920eb8..8e1a7c6，仅 apply.py + DESIGN_V02 §4 措辞 + 结果/证据/看板，范围干净，未改 dns.py / verify_v01 / WindowsBackend 真实执行方法）；Windows 本机复跑 apply 自测 **7/7 rc=0**（`-W error::SyntaxWarning`）、dns 自测 **9/9 rc=0**、verify_v01 **PASS 7 / SKIP 1 / FAIL 0**（SKIP=tkinter 环境差异）、repo_doctor 确定问题 0 rc=0——豆包自评扣 1 的"Windows 离线复跑待验收"缺口已由独立方补齐，该项不再成立。

**独立边界核查**（全部通过）：
- `_dns_core_status()` Windows 真实模式读取路径（USENV_STATE_DIR → LOCALAPPDATA/UsEnv/dns-state.json）与 dns.py:91-94 状态文件路径逐字一致，status 不会读错文件。
- 回滚语义核对：`dns_core_applied` 仅在核心 apply 成功后置位——核心自身事务失败时其内部已回滚、外层不重复 restore；`backend.set_dns()` 先于核心失败时仅回滚 v0.1，无双撤/漏撤路径。
- restore 幂等性：核心已干净时跳过核心恢复，v0.1 恢复失败后 state 不清除，重试可续；RestoreReport 首步 `restore_dns_core` 与 §4 恢复顺序一致。
- 自测 [7/7] 的 `_DRY_BACKEND = status_backend` 确有 `global _DRY_BACKEND`（apply.py:827）声明，非无效局部赋值。

**扣 1（质量）**：自测 [6/7] 用故障注入后端替换 `dns_core._DRY_BACKEND` 后未还原原对象，仅靠回滚清空收场——测试状态残留；本轮实证不构成对 [7/7] 的硬依赖（[7/7] 用 [1/7] 遗留后端亦可过），但测试用例间共享可变模块状态属卫生问题，后续用例应 save/restore 原后端引用。

**VERDICT: PASS 39/40**（完成 10/10、正确 10/10、质量 9/10、合规 10/10）。七步契约、回滚/恢复顺序、status 子状态与设计 §4 全部落实；Windows 真机验收仍按 §6 留待老大，不在本轮任何评分口径内。

**结论**：七步契约、回滚/恢复顺序、status 子状态与设计 §4 全部落实；Windows 真机验收仍按 §6 留待老大，不在本轮任何评分口径内。
