**VERDICT: PASS** · 总分 40 / 40 · 评审：doubao(self)

# 自评：2026-12-20-doubao-home-isolation-orchestration

> 分数只评价本任务的离线外层事务、GUI/diagnostics 接线和回归证据，不评价尚未执行的 Windows 真机矩阵，不表示整个隔离应用已交付。

## 分项

- 功能完整性：10 / 10  
  `engage()/disengage()/status()` 齐备；核心→预检→沙箱顺序、独立 UUID/`UsEnv_` 沙箱、六态与恢复点、GUI 一键入口和 diagnostics 只读摘要均已接线。
- 失败关闭与恢复正确性：10 / 10  
  预检/配置/启动失败整体回滚；terminate/delete/核心恢复互不阻断；UNKNOWN 保留恢复点；重试独立判定且不重复核心 restore；历史核心状态不被接管。
- 测试与证据：10 / 10  
  新增故障矩阵 46/46 PASS；十组回归 10/10，包括 apply 9/9、dns 9/9、realcheck 5/5、verify_v01 PASS 8 / FAIL 0、Sandboxie 90/90；输出、复现命令和 LF 哈希齐全。
- 边界与可维护性：10 / 10  
  公共诊断签名不变，复用既有 apply-state 和 Sandboxie 参数计划；未改核心/设计/agent-hub，未加 GUI 依赖，未做真实系统修改；真机与异步删除 UNKNOWN 均明确留给下一轮。

## 自测发现并已修正

1. 预检触发原因曾误计入回滚错误，已拆分 `trigger_error` 与本轮恢复错误。
2. UNKNOWN 重试曾继承上一轮错误，已改为每轮独立判定。
3. `engage()` 发现历史核心状态时的入口路径已补保护，不代替原入口恢复。
4. 回归驱动对 Sandboxie 合成 Windows fixture 额外强制 dry-run 的口径已纠正；最终 90/90，spike 与产品核心未改。

## 保留声明

- WorkBuddy 独立验收尚未完成。
- Windows、Sandboxie、浏览器、节点、出口 IP/DNS 真机证据为零；本自评不能替代下一轮真机矩阵。
- 真实异步删除缺少独立内容根回读时保持 UNKNOWN 和恢复点，不宣称完全恢复。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-20 15:05 档独立验收）

VERDICT: PASS 39/40（完成度 10 / 正确性 10 / 质量 9 / 合规 10）

独立验收口径：Windows 11 原生实跑（USENV_DRY_RUN=1 离线离线口径），哈希与代码逐行独立审读，豆包自评未重跑 Windows 的留白由授权口径补齐，不计扣。

独立核验全部属实：

1. **范围干净**：git diff-tree a709786 恰 11 路径（home_isolation.py 新增 653 行 + gui.py/diagnostics.py 接线 + 结果/证据/看板），apply.py / sandboxie_backend.py / DESIGN_V01–V04 / agent-hub 零改动（LF SHA-256 复算 9/9 逐字一致，含只读三件套哈希锁定）。
2. **Windows 原生实跑补齐**：故障注入测试 **46/46 PASS RC=0**；回归驱动 **10/10 组 PASS FAIL 0 RC=0**（apply 9/9、dns 9/9、realcheck 5/5、verify_v01 FAIL 0、Sandboxie 90/90、v03 26/26、GUI 6/6+9/9+4/4、diagnostics 5/5）——与申报完全一致。
3. **独立边界探针 11/11 PASS RC=0**（results/evidence/2026-12-20-workbuddy-home-isolation-edge.py/.txt，本方新写）：engage 成功→isolated 且 delivered=False；已有事务时二次 engage 失败关闭（ACTIVE_OR_LEGACY_STATE_REQUIRES_RESTORE）；disengage 完整恢复 + 幂等；预检/配置/启动三类注入失败均整体回滚且不误报恢复；历史核心状态（无 home_isolation 键）不接管、不盲目清理（CORE_STATE_OWNERSHIP_UNKNOWN）。
4. **代码逐行审**：engage 九步核心→预检→spec→configure→launch 顺序与 DESIGN_V04 §2/§3 对齐；预检 ok is not True 即失败关闭；每轮恢复独立判定（errors/unknowns 重置）；core_restored 防重复 restore；UNKNOWN 恒带恢复点；GUI home_* 复用 _v03_guard 非 real 强制 dry-run；diagnostics 摘要只读、异常 fail-closed、公共签名不变。
5. 探针初版 4 处 FAIL 均为本方夹具口径错误（_DryBackend 类名、FakeNode 结构、未重置 dns backend/_LAST_REPORT、默认 sb.preflight 在无 Sandboxie 环境拒 DRY_RUN 属正确失败关闭），已修正后全绿，豆包代码无缺陷。

扣 1（质量）：

- `_core_restore()`（home_isolation.py:416）以 `if "无法" in str(exc) or "状态" in str(exc)` 中文消息字符串匹配判定 CORE_RESTORE_READBACK_UNKNOWN——当前 apply.restore() 全部 ApplyError 消息为中文（"应用状态损坏，拒绝盲目恢复"等）实测命中无漏，但属脆弱启发式，未来任何英文消息将静默漏记 UNKNOWN。建议改按异常类型/错误码判定。
- `SandboxieLifecycle.configure()`（home_isolation.py:323-324）连续两次 `self._run(sb.box_inventory_command(ini))`，第一次结果被丢弃且无注释说明意图，属冗余命令执行。

程序性说明（不计扣）：本任务交付时未走 claim 认领、任务头 front-matter 未更新（仍 open/null），由验收方置 done 并注明；后续交付请保持认领→置状态闭环。

结论：六条验收标准全部满足，离线编排+状态机+GUI/diagnostics 接线验收通过；DESIGN_V04 §11 第 3 步剩余部分完成。下一步为 §11 第 4 步（故障注入/真机矩阵），真机项仍需 Windows 11 家庭版管理员环境人工执行，本评审不构成真机交付。
