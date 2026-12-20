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
