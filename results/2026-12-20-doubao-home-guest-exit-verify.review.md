**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 家庭版来宾出口校验自评

## 评分

| 维度 | 得分 | 说明 |
|---|---:|---|
| 任务要求覆盖 | 10 / 10 | 五类来宾检查、严格 JSON、engage 前置门禁、失败关闭和 UNKNOWN 均已接线 |
| 测试与回归 | 10 / 10 | 专项 19/19、三次迁移矩阵 65/65、Sandboxie 90/90、十组回归 10/10 |
| 证据与保护边界 | 10 / 10 | 核验 37/37；LF 哈希、三次迁移披露、保护文件及方法哈希完整 |
| 真机可验证性 | 9 / 10 | 命令、字段、恢复和验证方式已明确；Windows 原生复跑与真实网络路径尚未执行 |
| **合计** | **39 / 40** | **达到 PASS 门槛，但仅为离线自评** |

## 扣分与未决项

扣留 1 分：真实 Windows 11 / Sandboxie / 代理停止恢复 / 来宾出口与 DNS 证据仍为零，不能证明真机隔离验收通过。

本自评不替代 WorkBuddy 独立评审。历史任务和前两次迁移驱动没有改动；本轮 65/65 仅指第三次临时迁移重放。未执行真实 PowerShell、Start、网络、DNS、代理或系统修改，应用仍未交付。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-20 22:05 档，提交树 5028f97）

VERDICT: PASS 39 / 40（完成度 10 · 正确性 10 · 质量 9 · 合规 10）

### 核验结论

1. **范围**：`git diff-tree` 实证 5028f97 恰 15 路径，业务改动仅 `sandboxie_backend.py`、`home_isolation.py`、`REAL_MACHINE_CHECKLIST_HOME.md` §0.3 第 3 条；apply.py/gui.py/diagnostics.py/DESIGN 及 5 份历史测试驱动哈希全部未动（保护表 11/11 独立复算 PASS）。
2. **哈希**：交付 11 项 LF SHA-256 独立复算（`results/evidence/2026-12-20-workbuddy-home-guest-exit-verify-hash-recheck.py`，rc=0）**11/11 逐字一致**；保护对象 11/11 PASS。合计 22/22。
3. **Windows 原生实跑（本档补齐自评扣 1 的 Windows 留白，授权口径不计扣）**：专项自测 **19/19**、三次迁移矩阵 **65/65**（BASE_REPLAY 46/46、LOCKED_HISTORICAL_FILES_UNCHANGED=PASS）、十组回归 **10/10 FAIL 0**、Sandboxie 适配器 **90/90**，全 rc=0。证据 `results/evidence/2026-12-20-workbuddy-home-guest-exit-verify-windows-verify.txt`。
4. **独立边界探针 22/22 rc=0**（`...-workbuddy-home-guest-exit-verify-edge.py/.txt`，夹具口径错误 2 次修正后全绿）：A 组 normalize_exit_ip 三态（zone 后缀/环回组播链路本地拒绝、压缩格式）；B 组 active 解析 12 项（多字段/缺字段/伪造 Source/事务不匹配/非严格 bool 1/非法与环回 IP/小写国家码全拒绝、宿主 IP 不可解析→GUEST_HOST_EXIT_UNKNOWN 失败关闭、同 IP 无代理→UNATTRIBUTED、国家不符→MISMATCH、多行杂物整体拒绝、**原始 IP 不进解析报告**）；C 组 stopped 解析 5 项（**来宾自称停止/恢复一律 UNKNOWN 不可通过**、宿主覆盖后通过、DirectExitIP/DirectDNSObserved→DIRECT_FALLBACK_OBSERVED、非法直连 IP 拒绝）；D 组命令形态 2 项。探针第 3 项"多行杂物整体拒绝"与 result §4 申报一致。
5. **diff 逐行审**：engage 接线顺序与申报一致（stage=guest_network_verifying → verify → 五类检查 + source/host_source 严格比对 + checks 键集合恰等 + errors/unknowns 空 → 才 phase=isolated，否则进既有回滚链）；`injected_unknowns` 并入最终 unknowns 的修复属实（原实现会被回滚报告覆盖）；恢复后再次 active 探针确认代理路径（非仅进程存活）语义正确；DryRun 显式合成实现与真机来源分离。
6. **三项披露核实**：第三次临时迁移重放披露属实（输出含 ACTUAL_REPLAY_PLATFORM=Linux，未冒充 Windows）；真机 UNKNOWN 清单与边界声明（REAL_MACHINE_EXECUTED=False 等）属实；清单 §0.3 第 3 条改写忠实反映实现且保留真机复核要求。

### 扣分项（1 分，证据质量）

- 交付验证器 `2026-12-20-doubao-home-guest-exit-verify-verify.py:234` 的 `LF_ONLY_DELIVERY_TEXT` 对**工作树原始字节**断言 `b"\r" not in ...`——Windows CRLF checkout 下必挂，Windows 原生复跑 **rc=1 failures=1**（36/37）。该断言混淆"提交内容 LF"与"工作树字节"，属"断言禁依赖平台隐式差异"已知条款（PLATFORM_GUIDE 明文）在新文件复发。LF 归一化后 11/11 哈希逐字一致，实质不受影响，按证据质量扣 1；建议返工方式：改断言 `git show HEAD:` 提交 blob 或 LF 归一化比较（不改已锁哈希的历史文件）。

### 观察项（不计扣）

- `diagnostics._home_isolation_summary()` 白名单字典未透出新增 4 字段（guest_network_verified/source/host_source/checks），status() 已有但诊断摘要丢弃——真实缺口，已立下一片任务（非本任务授权范围，不计扣）。
- `gui.py home_engage` 日志行（:483）未含 guest_network_verified，仅 phase/delivered/dry_run；状态面以 diagnostics 为准。
- result §8"结果与自评文件不做自指哈希"口径清晰；本档评审新增证据哈希（LF 归一）：windows-verify.txt 40 行 aa31e28af7e8e6e8528d4fff606da7754e16af3be43c95d6649def189fc45c41、edge.py 135 行 44ee06055c249f37467baf0d4e3d2236fa48054e544cfd76ee5013e7fba8a19a、edge.txt 23 行 d81163e209dd878ae8b8b31bb08f7bd1de495b0184b68900c6fbf6271f3867e2、hash-recheck.py 74 行 b3cf93f9a86017cad08be631f5176ee4717fe9ae98efe545efc5b818ea3c058c。
