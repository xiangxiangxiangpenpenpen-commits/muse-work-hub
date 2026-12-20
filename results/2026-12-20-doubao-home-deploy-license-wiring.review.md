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

---

## 独立评审

评审人：第三方（WorkBuddy，2026-12-20 18:05 档，Windows 11 原生核验）

VERDICT: PASS 40/40（完成度 10 · 正确性 10 · 质量 10 · 合规 10）

逐项核验（Windows 11 原生实跑，均为本轮真实输出）：

1. **Windows 原生补齐自评扣 1 的复跑缺口**：仓库根 `PYTHONPATH=us-env USENV_DRY_RUN=1 python -m us_env.gui --selftest-home-deploy` **16/16 PASS rc=0**（[10/16]–[16/16] 全过，含四类失败关闭、诊断摘要脱敏、样例不可直接放行、三处未交付标注断言）。Windows 复跑系任务授权口径（由 WorkBuddy 执行），该项空缺不计扣，自评 39/40 不倒改。
2. 交付核验器 Windows 原生实跑 **21/21 PASS rc=0**（GUI_VALID_ONLY_KWARG / GUI_FAIL_CLOSED_HINT / DIAGNOSTIC_REUSES_CONTRACT / SAMPLE_CANNOT_PASS / LOCAL_RECORD_IGNORED / UNDELIVERED 三处 / 六个保护对象哈希全过；REAL_MACHINE_EXECUTED=False 如实）。
3. 既有外层事务故障矩阵 **46/46 PASS rc=0**、十组回归 **10/10 FAIL 0 rc=0**（本机原生复跑，零回归）。
4. **LF SHA-256 独立复算 14/14 逐字一致**（含 gui.py 1585 行 4e086233…、diagnostics.py 278 行 05370746…、样例 2f6ffa04…、INDEX/status.html 生成物），复算脚本与输出入库 results/evidence/2026-12-20-workbuddy-deploy-license-wiring-hash-recheck.py/.txt（哈希先实算再落笔）。
5. diff 逐行审：仅 `status=="valid"` 才构造 `deployment_record=` 传 engage，其余空调用保持既有预检失败关闭；`read_home_deployment_record` 复用 `sandboxie_backend._validate_record`，校验契约不分裂；摘要只含 status/valid/reason 固定原因码、不含许可字段；`.gitignore` 精确文件名（`.sample.json` 不受影响）；交付范围干净未碰保护对象（verify PROTECTED 六项 + 独立 diff 审查一致）。
6. 任务 6 条验收标准逐条闭环；真机清单 §0.3 门禁 1（GUI 未传 deployment_record）由本交付解除。

观察项（不计扣）：

- `read_home_deployment_record` 对 `_validate_record` 用宽 `except Exception` 吞异常——失败关闭方向正确、原因码本就是固定枚举，但真机排查时仅得 DEPLOYMENT_RECORD_INVALID 无细分；后续真机验收轮可评估把异常类别写入日志（仍不入报告）。
- selftest [10/16] 夹具用 `offline-test-only` tier 依赖 `_validate_record` 接受任意非 unknown 字符串——当前契约如此，非缺陷；若未来收紧白名单该夹具需同步更新。
