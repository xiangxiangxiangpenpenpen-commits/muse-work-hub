**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self) · 评审人：self

# 自评：2026-12-20-doubao-home-proc-identity

> 本自评只覆盖进程身份三要素离线实现、兼容入口、合成数据测试和清单指定状态行，不替代 WorkBuddy 独立评审，也不表示 Windows 原生进程或 Sandboxie 真机核验已完成。

## 分项

- 完成度：9 / 10  
  已实现 PID + 映像路径 + StartTime 三要素报告及严格布尔入口，固定 1.0 秒容差，缺失证据输出 UNKNOWN 原因码；原四参数调用保持仅 PID 子集语义。续编号 14 项自测、65 项矩阵和十组回归全过。扣 1：本方未执行 Windows 11 原生重放，按任务授权留待 WorkBuddy 补齐。
- 正确性：10 / 10  
  映像路径要求启动基线、当前观测与 `spec.browser_path` 三方规范化一致；StartTime 超容差拒绝，容差内及边界通过。路径/时间/记录/枚举缺失均失败关闭并在报告 `unknowns` 留码，不匹配进入 `errors`。
- 质量：10 / 10  
  时间解析覆盖带时区 ISO、WMI/CIM、UTC datetime 与 Unix 秒；无时区时间、非有限值及极端数值不猜测、不放行。报告只含原因码和 PID，不包含路径或时间正文；旧布尔签名仅追加关键字可选参数，原分支返回值保持不变。
- 合规性：10 / 10  
  实现仅改 `sandboxie_backend.py` 和清单 §0.3 第 2 条；`home_isolation.py` 无需修改，`apply.py`、GUI、诊断、DESIGN 和 agent-hub 零改动。未执行 PowerShell/tasklist/wmic、真实进程查询或 Sandboxie 操作，未修改真实系统。

## 实际测试发现

- 首轮专项测试 15 条断言通过，其中报告脱敏与三要素匹配同属第 91 项；合并为一条后冻结为 14 项续编号测试，最终 14/14 PASS。
- 终审补充超大整数 StartTime 的 `OverflowError` 失败关闭保护，并在第 98 项同时覆盖无时区时间和极端数值；代码变更后已重新执行全部专项、65 项矩阵和十组回归。
- 既有回归中的 Sandboxie 原 90 项仍全部通过，旧调用 `2\n100\n200\n` 对 `[100,200]` 返回 True，缺 PID 或空预期仍返回 False。

## 保留声明

- Windows 原生重放尚未由本方执行；Linux、合成 inspector 和手工构造身份表不是 Windows 真机证据。
- `home_isolation.launch()` 的旧四参数调用按任务要求保持原语义；本交付提供严格核验能力，但没有真实执行器向它提供启动基线与当前观测，不能据此宣称现有真机链路已经完成三要素验收。
- 未执行真实 Sandboxie 安装、配置、启动、终止、删除、进程枚举、浏览器隔离或出口 DNS 操作；应用继续保持“真机验收前未交付”。
