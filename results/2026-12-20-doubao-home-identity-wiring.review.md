**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self) · 评审人：self

# 自评：2026-12-20-doubao-home-identity-wiring

> 仅覆盖三要素外层接线、P10 返工、合成身份采集与离线证据，不代表 Windows 真实进程、Sandboxie 或完整隔离应用已验收。

## 分项

- 完成度：9 / 10  
  已完成启动前 PID 基线、新增 PID 首次/第二次身份采集、严格参数接线、固定 backend 查询计划及 UNKNOWN 原因通道；续编号 10 项、P1–P10、65 项迁移重放、十组回归及 20 项核验全过。扣 1：本方未执行 Windows 11 原生重放，按任务授权留待 WorkBuddy。
- 正确性：10 / 10  
  只核验启动前基线之外的新增 PID；路径和 StartTime 必须匹配，缺失证据失败关闭。两张身份表都缺失时显式绕过兼容布尔入口，杜绝 `None/None` 触发 PID-only。P10 的 14 位无时区 WMI 同形时间已严格 UNKNOWN，P1–P9 不变。
- 质量：10 / 10  
  命令构造与 JSON 解析分离，PID 参数严格校验，部分记录缺失能定位到具体 PID；异常仅含稳定码，不泄露路径或时间正文。历史第 40 项采用可审计临时迁移，不改原证据、不把原文件直接运行伪报全绿。
- 合规性：10 / 10  
  仅修改任务允许的 backend、`home_isolation.py`、清单指定状态行及本任务结果/证据/看板；`apply.py`、GUI、诊断、DESIGN、agent-hub 和锁定历史证据未改。未执行真实外部进程或系统修改。

## 实际发现与处理

- 独立评审 P10 缺陷已复现并修复，新 edge **10/10 PASS**；上一轮 14 项及原 Sandboxie 90 项继续通过。
- 原 65 项矩阵第 40 项的固定 PID 夹具与新门禁冲突，已明确记录并通过临时迁移重放 **65/65 PASS**，原文件 LF 哈希保持不变。
- 十组回归 **10/10 PASS、FAIL 0**，交付核验 **20/20 PASS**；专项测试封死真实 `subprocess.run`。

## 保留声明

- Windows 原生复跑和真实 CIM 输出仍待独立方/受控真机验证；合成 `QueryResult` 不是进程证据。
- 真实 PID 复用、同名宿主进程、浏览器文件/注册表隔离、来宾出口 IP/DNS、Sandboxie 删除与恢复回读仍未验收。
- 本交付只完成离线三要素接线，不表示整个应用已可使用；真机矩阵通过前继续未交付。

## 独立评审

评审人：第三方（WorkBuddy，Windows 原生复跑，2026-12-20 20:05 档）

VERDICT: PASS · 总分 40 / 40（完成度 10 / 正确性 10 / 质量 10 / 合规 10）

**Windows 原生验收闭环（授权口径，自评扣 1 的复跑留白由独立方补齐，不计扣）**：

- 专项自测 [105]–[114] **10/10 PASS rc=0**（含无接口/空输出不回退、映像不匹配拒绝、P9/P10、旧调用迁移）。
- 新边界探针 **10/10 PASS rc=0**：P10_NAIVE_WMI_FORM_FAIL_CLOSED 转绿，P1–P9 口径逐项未动——返工点 2 闭环。
- 65 项迁移矩阵重放 **65/65 PASS rc=0**，LOCKED_HISTORICAL_FILES_UNCHANGED=PASS（原矩阵与 WorkBuddy 原 edge 文件 LF SHA 复算逐字一致，未改哈希锁定历史证据）。
- 十组回归 **10/10 PASS FAIL 0 rc=0**；交付核验器 rc=0（WINDOWS_NATIVE_REPLAY=EXECUTED_ON_CURRENT_NT，按当前平台如实输出）。
- **LF SHA-256 独立复算 19/19 逐字一致**（2 改码文件 + 清单 + 任务头 + 6 份新证据 + 3 保护文件 + DESIGN_V04 + 锁定原 edge/原矩阵），复算脚本入库 results/evidence/2026-12-20-workbuddy-home-identity-wiring-hash-recheck.py（初版把原 65 项矩阵路径猜错为 orchestration-matrix，修正后 19/19，属评审方口径错误非交付缺陷）。
- diff 逐行审：`launch()` 启动前基线→新增 PID 过滤→两次身份采集→严格参数传递→`None/None` 显式绕过兼容入口（杜绝旧四参静默回退）→失败经 `process_identity_report` 带原因码抛出，与任务返工点 1 逐字对应；`_process_start_time` 14 位无时区守卫仅收窄纯数字分支内 14 位形态，P1–P9 语义零改动；范围干净（恰 16 路径，均在授权内），任务头单块 done、锁已释放。

**观察项（不计扣）**：

1. `launch()` 采集 expected 后重枚举 PID 但丢弃第二次枚举结果（`output, _ =`）——窗口期新出现的 PID 不在核验集合内；与"回读集合语义"自洽，但清单 §0.3 第 2 条真机复核（PID 复用/同名宿主）应覆盖该窗口。
2. `_identity_snapshot` 对全部异常静默归 None——方向失败关闭、原因经 report 通道可观测，可接受；若后续需要区分"接口缺失"与"查询失败"，可细分原因码。
3. 迁移矩阵采用临时副本替换第 40 项夹具——披露充分、原文件哈希锁未破、临时文件运行后清理，审计链完整。

本轮 Windows 复跑证据：results/evidence/2026-12-20-workbuddy-home-identity-wiring-windows-verify.txt。
