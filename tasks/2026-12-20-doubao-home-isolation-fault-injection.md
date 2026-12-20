---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T15:27:43+08:00
---

# 任务：家庭版一键隔离——离线故障注入矩阵与回滚完备性加固（DESIGN_V04 §11 第 4 步第一片）

**派发：WorkBuddy（2026-12-20 15:05，主线第 3 步验收 PASS 39/40 后续派）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主认领）**
**依据：DESIGN_V04 §11 第 4 步"故障注入/所有权/敏感信息扫描/跨平台重放/真机矩阵"；真机矩阵需老大受控环境人工执行，本片只做离线可完成部分。另承接上任务独立验收两个真实返工点（PASS 39/40 扣 1 项）。**

## 背景（已完成的基础，直接复用）

- `us-env/us_env/home_isolation.py`（653 行）：engage/disengage/status 已过独立验收（46/46 故障注入 + 10/10 回归 + 监工独立探针 11/11 全 rc=0）。
- 上任务独立评审（`results/2026-12-20-doubao-home-isolation-orchestration.review.md` 独立评审段）确认两个质量返工点：
  1. `_core_restore()` 以中文异常消息字符串匹配（"无法"/"状态"）判定 UNKNOWN，属脆弱启发式；
  2. `SandboxieLifecycle.configure()` 首次 `box_inventory_command` 调用结果被丢弃（冗余执行）。

## 目标

把"故障注入"从单任务自测升级为**可重复运行的离线故障注入矩阵**，并修掉两个返工点。**真机项一律不做。**

## 要求

1. 修返工点 1：`_core_restore()` 的 UNKNOWN 判定改为按异常类型/稳定错误码判定（可给 ApplyError 增加只读属性或按错误码归类），删除中文消息字符串匹配；行为保持当前全部场景语义不变（既有 46 项测试全过为回归底线）。
2. 修返工点 2：删除或注明 `configure()` 首次丢弃结果的 inventory 调用（若确有预热/握手意图则写注释并保留单次）。
3. 新增 `us-env/us_env/home_fault_matrix.py`（或并入既有测试驱动，风格自定但写进结果文件）：把上任务 46 项故障注入 + 以下新增场景整合为一个可重放矩阵——
   - 事务所有权：engage 中途状态损坏/篡改 transaction_id；
   - 敏感信息：home_isolation 状态、错误、unknowns 全程不泄露节点 raw/secret/订阅内容（复用 apply 脱敏口径）；
   - 跨平台重放：矩阵脚本在 Windows 与 Linux 均可 rc=0 跑通（断言禁止依赖平台隐式换行/路径差异，见 PLATFORM_GUIDE 已有条款）；
   - 回滚完备性：核心回滚后 `isolation_active` 门禁必为 False（auto-tz 守护不得在非隔离态误触发）。
4. 运行既有回归（apply 9/9、dns 9/9、realcheck 5/5、verify_v01、Sandboxie 90/90、GUI 三套、diagnostics）确认零回归。
5. 证据放 `results/evidence/`，LF SHA-256 写入结果文件。

## 边界（硬）

- 只改/新增：`home_isolation.py`（仅上述两处返工）、新矩阵脚本、本任务结果/自评/证据、看板。**不改 apply.py 核心 GAP-1/2 逻辑语义、不改 sandboxie_backend.py spike、不改 DESIGN_V01-V04、不改 agent-hub。**
- 不安装 Sandboxie、不连真实节点、不做真实系统修改；dry-run 只证明编排与状态机。
- 真机矩阵（DESIGN_V04 §11 第 4 步 Windows 真机部分）不在本片范围，等老大受控环境。

## 交付

1. `home_isolation.py` 两处返工修复（最小 diff）。
2. 故障注入矩阵脚本 + Windows 本机 rc=0 证据（Linux 侧可留白由监工或 CI 补）。
3. `results/2026-12-20-doubao-home-isolation-fault-injection.result.md` + `.review.md`（首行 VERDICT）。
4. 先 claim 认领（`python tools/claim.py claim <任务名> --worker doubao`），完成后任务头置 done，显式路径提交、commit 带 `[skip ci]`，release 锁。
