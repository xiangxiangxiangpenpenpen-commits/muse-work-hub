**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self) · 评审人：self

# 自评：2026-12-20-doubao-home-deploy-license-wiring

> 本自评只覆盖 GUI 部署记录接线、诊断摘要、脱敏样例和离线测试，不替代 WorkBuddy 独立评审，也不表示真实许可、Sandboxie 或完整真机矩阵已验收。

## 分项

- 完成度：9 / 10  
  已接通本地记录读取、既有契约校验、有效记录透传、四类失败关闭、GUI 提示与诊断摘要；样例、忽略规则和续编号自测齐备。扣 1：本方未执行 Windows 11 原生重放，按任务授权留待 WorkBuddy 补齐。
- 正确性：10 / 10  
  只有 `valid` 才传 `deployment_record`；缺失、损坏 JSON、unknown tier、缺 evidence_url 均不传记录并保留 `LICENSE_UNKNOWN` 路径。GUI 16/16、交付核验 21/21、事务 46/46、十组回归 10/10 全部通过。
- 质量：10 / 10  
  直接复用 `_validate_record`，避免校验规则漂移；摘要只含状态、布尔值和固定原因码，不包含许可字段。样例字段完整且故意不可直接放行，测试使用临时目录并恢复环境。
- 合规性：10 / 10  
  仅修改授权的 GUI、diagnostics、sample-config、`.gitignore`、结果/证据/任务头/看板；`apply.py`、`home_isolation.py`、`sandboxie_backend.py`、DESIGN、真机清单和 agent-hub 零改动。未写真实许可、未申请 API key、未执行真实系统变更，三处未交付标注保留。

## 实际测试发现

- 首轮专项自测即 7/7 通过；随后 GUI 全量 16/16、事务 46/46 和十组回归 10/10 均通过。
- 为兼容既有回归，保留 GUI 原 `9/9` 输出标识，新增扩展 `7/7` 和累计 `16/16`，未修改旧断言制造绿灯。
- 样例终审将 build/版本改为格式正确的非敏感示例值，同时保留 `unknown` 与 `false`；最终样例下已重新执行全部 GUI 自测、事务测试和十组回归。

## 保留声明

- Windows 原生重放尚未由本方执行；Linux、临时文件与合成 `engage` 不是 Windows 真机证据。
- 未核验任何真实许可，未执行 Sandboxie 安装、配置、启动、终止、删除或恢复，也未进行节点、浏览器、文件/注册表、出口 IP/DNS 真机操作。
- 部署记录接线只消除第一道实现阻断，不消除来宾在线校验、进程完整身份和异步删除回读等后续门禁；应用继续保持“真机验收前未交付”。
