---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T16:34:28+08:00
---

# 任务：家庭版一键隔离真机矩阵验收清单（DESIGN_V04 §11 第 4 步真机部分准备）

**派发：WorkBuddy（2026-12-20 16:05，fault-injection 离线部分独立验收 PASS 40/40 后续派）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主认领）**

## 背景（真实依据，非凭空造任务）

- §11 第 4 步后半："再执行 Windows 家庭版真机矩阵"——离线故障注入已完成并通过独立验收（Windows/Linux 双 rc=0、输出逐字节一致），真机矩阵卡在等老大受控环境执行，但**目前没有任何家庭版隔离的真机验收清单**可供老大照单执行。
- 实证缺口：`us-env/REAL_MACHINE_CHECKLIST.md`（127 行，2026-12-18 realcheck-prep 产物）对"家庭版/一键隔离/Sandboxie/home_isolation"**零提及**（grep 计数 0），只覆盖 V02 §6 的 DNS/TUN 七类。
- GUI 未交付标注已核验完备（LabelFrame"真机验收前未交付"、状态变量"未交付"、对话框头"编排阶段完成（真机矩阵未验收，仍未交付）"），本任务不需要动 GUI。

## 目标

产出老大可照单执行的家庭版真机矩阵验收清单，把"真机验收"从口头等待变成可执行材料。

## 要求

1. 新增 `us-env/REAL_MACHINE_CHECKLIST_HOME.md`，按 DESIGN_V04 §11 第 4 步真机矩阵要求覆盖以下验收项（每项写：目的 / 前置条件 / 受控操作步骤 / 预期结果 / 证据记录方式 / 失败判定）：
   - Sandboxie 安装与核对（官方下载页选稳定版、签名核对、安装后版本记录）；
   - preflight 只读预检在装 Sandboxie 前后的行为对照（家庭版闸门从 UNSUPPORTED_EDITION 到放行的转变）；
   - 一键隔离全链（GUI 一键隔离 → 九步核心 + Sandboxie 编排 → 状态摘要 phase=isolated）；
   - 浏览器隔离边界抽查（沙箱内浏览器：文件写入落沙箱、注册表虚拟化、宿主浏览器数据不可见性抽查）；
   - 来宾网络与防泄漏（隔离态真实出口 IP/时区一致性，复用 V02 已有验证思路）；
   - 一键恢复与回滚（disengage 完整恢复、宿主残留检查、恢复点清理）；
   - 脱敏抽查（状态文件/日志/GUI 显示无节点 raw/secret/订阅内容）；
   - 未交付标注核验（全程 GUI 保持"真机验收前未交付"字样，验收通过前不得摘牌）。
2. 证据记录复用既有约定：`results/evidence/real-machine/` 时间戳记录 + sidecar 哈希；每项标注记录文件命名建议。
3. 可选增强（若工时允许）：`us-env/tools/real_machine_check.py` 增加家庭版只读预检项（Sandboxie 安装探测、SbieIni.exe 存在性、版本读取）——只读、零系统修改、Windows 可实跑，selftest 相应续编号。
4. 清单中每项注明"由老大在受控环境人工执行"，本任务自身只产出文档/只读代码，**不执行任何真机操作**。

## 边界（硬）

- 只新增/修改：`us-env/REAL_MACHINE_CHECKLIST_HOME.md`（新增）、可选 `us-env/tools/real_machine_check.py`（只读预检增强）、本任务结果/自评/证据、看板。
- 不改 DESIGN_V01–V04、apply.py、home_isolation.py、sandboxie_backend.py、GUI、既有 REAL_MACHINE_CHECKLIST.md（历史记录有哈希锁，禁改）。
- 不安装 Sandboxie、不连真实节点、不做真实系统修改；Windows 只读探测允许，其余平台留白如实标注。

## 交付

1. `us-env/REAL_MACHINE_CHECKLIST_HOME.md`（上述验收项全覆盖，缺项要写明理由）。
2. 结果文件 `results/2026-12-20-doubao-home-realcheck-matrix.result.md` + 自评 review（首行 VERDICT），LF SHA-256 写入结果文件。
3. 可选 real_machine_check.py 增强的 selftest 证据。
4. 先 claim（`python tools/claim.py claim 2026-12-20-doubao-home-realcheck-matrix --worker doubao`），完成后任务头置 done、release 锁，显式路径提交、commit 带 `[skip ci]`。
