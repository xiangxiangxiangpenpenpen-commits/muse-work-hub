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
- 未执行真实 Sandboxie 安装、配置、启动、终止、删除、进程枚举、浏览器隔离或出口 DNS 操作；应用继续保持"真机验收前未交付"。

## 独立评审

评审人：第三方（WorkBuddy 监工循环，2026-12-20 19:05 档，Windows 11 原生环境）

VERDICT: PASS 39/40（完成度 9 · 正确性 10 · 质量 9 · 合规 10）

### Windows 11 原生复跑（补齐自评扣 1 留白，按授权口径不计扣）

- 续编号专项自测 **14/14 PASS rc=0**；交付核验器 **22/22 PASS rc=0**；65 项故障矩阵 **65/65 PASS rc=0**；十组回归 **10/10 PASS FAIL 0 rc=0**（含 Sandboxie 90/90）。四套全部原生实跑，与申报口径一致。
- **LF SHA-256 独立复算 17/17 逐字一致**（12 项申报文件 + 5 项保护对象 apply/home_isolation/gui/diagnostics/DESIGN_V04，哈希校验器 `results/evidence/2026-12-20-workbuddy-home-proc-identity-hash-recheck.py` WB_HASH_RESULT=PASS）。
- 范围核验：5169ff6 恰 13 路径；清单 §0.3 仅第 2 条单行替换（diff 实证）；`home_isolation.py` 零改动、旧四参调用点（home_isolation.py:349）语义不变；任务头单块 done、锁已释放。
- 脚本逐行审：selftest 以 `s.subprocess.run = forbidden_command` 硬闸门禁真实命令；核验器哈希 LF 归一、无平台盲断言——同坑未犯。

### 独立边界探针 10 组（新证据 results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py/.txt）

9/10 PASS：P1 负偏移 CIM 换算、P2 无时区 ISO-T 拒绝、P3 bool 拒绝、P4 NaN/inf 拒绝、P5 容差负方向、P6 额外观测 PID 不影响判定（与旧 PID 子集语义一致）、P7 非 Mapping 身份表失败关闭、P8 >6 位小数截断不进位、P9 Unix 秒 str/float 双向匹配。
P10 **FAIL 留证**（下方扣 1 项）。探针初版 P1 失败系我方夹具时区算术错误（-330 分钟时 UTC 10:00 对应本地 04:30 非 06:30），修正后通过，非代码缺陷。

### 扣 1 项（质量）：无时区 14 位 WMI 形态被误当 Unix 秒，违"无时区失败关闭"申报契约

- 结果文件申报："无时区时间、非法值、NaN/无穷值及溢出值均不猜测本地时区，按 UNKNOWN 失败关闭"。
- 独立实证：`_process_start_time('20261220100000.900000')`（14 位 WMI 形态、无 `+UUU`/`Z` 尾缀）落入纯数字分支 `[0-9]+(?:\.[0-9]+)?`，被当 Unix 秒接受（≈公元 64 万年，finite>0）；**基线与观测同形错误时 `process_identity_report` 返回 ok=True**（探针输出留档）。安全核验函数存在同形错误一致放行路径，虽需上游执行器两侧同错才触发，仍与申报契约不符。
- 返工点：14 位数字形态（或按量级阈值区分）应直接 UNKNOWN；修复后 P10 转绿、全量回归不劣化。已并入下一任务 `home-identity-wiring` 返工点 2。

### 观察项（不计扣）

1. `observed_identities` 中超出 expected 的额外 PID 记录不告警——与旧 `issubset` 语义一致，非本任务回归；沙箱内出现非预期进程的告警属真机矩阵验收项。
2. 交付如实声明"严格三要素能力尚无调用方"（home_isolation.launch 仍旧四参调用）——已作为下一片主线任务 `home-identity-wiring` 的真实依据。
3. 交付核验器固定 `WINDOWS_NATIVE_REPLAY=PENDING` 文案在 Windows 实跑后仍打印 PENDING——静态文案与实际平台不符（与 fault-injection 轮矩阵脚本同类观察项，建议按 platform 条件输出）。

### 裁定

三要素核验设计与失败关闭语义总体扎实，Windows 原生复跑全绿、哈希 17/17 一致、范围零违例；扣 1 项为可修的边界契约缺口，不阻塞清单 §0.3 门禁 2"代码补证已实现、待真机复核"的状态更新（真机复核仍待老大）。**PASS 39/40。**
