---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T15:05:00+08:00
---

# 任务：家庭版一键隔离——外层事务编排 + GUI 一键入口接线（DESIGN_V04 §11 第3步剩余）

**派发：WorkBuddy（2026-12-20 12:36，审查方纠偏后拉回主线）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主规划/拍板/认领）**
**依据：DESIGN_V04 §11 第3步"修改 apply.py 的 GAP-1/2 与 home_isolation.py 外层事务，接入 GUI / diagnostics；保持 §3.1 公共接口"。其中 GAP-1/2（apply.py）与 sandboxie_backend.py 适配器 spike 已完成，本任务补剩下两块：外层事务编排 + GUI 入口接线。这是主线真实缺口，不是评审套娃任务。**

## 背景（已完成的基础，直接复用，不重做）

- `us-env/us_env/apply.py`：核心 GAP-1/2 已实施（真实出口时区不回退节点名、严格清 DNS 缓存、失败回滚尽力执行且保留状态）。公共 `apply(node)` / `restore()` / `status()` 签名与报告字段不变。
- `us-env/us_env/sandboxie_backend.py`（spike，562 行）：只读预检 `SandboxSpec`、闭路径（ClosedFilePath/ClosedKeyPath）、官方命令计划与回读、90/90 离线故障注入，**但只到"计划层"，无生命周期执行器、未接入编排**。

## 目标

新增外层事务编排模块，把"核心隔离（apply）+ 沙箱隔离（sandboxie_backend）"串成一个可一键触发、失败整体回滚的事务，并在 GUI 暴露一键入口。**保持 §3.1 公共接口不变，不侵入 apply.py 核心逻辑。**

## 要求

1. 新增 `us-env/us_env/home_isolation.py`：实现 `engage()` / `disengage()` / `status()` 三个函数（签名自定但要稳定、写进结果文件）。`engage()` 顺序遵循 DESIGN_V04 §2/§3：先核心隔离（复用 apply.apply 的 GAP-1/2 修复链），再沙箱预检（复用 sandboxie_backend 只读预检），预检不过则**失败关闭、整体回滚核心**，不回退成"无沙箱假成功"。
2. 事务所有权：每个事务用独立 `SandboxSpec`（唯一事务 ID、UsEnv_ 命名空间沙箱名、闭路径配置）；`disengage()` 逆序回滚核心 + 清理沙箱（terminate + delete_sandbox），任一撤销失败记录错误且继续， UNKNOWN 不显示"已完全恢复"。与 DESIGN_V02 的事务所有权/UNKNOWN 原则一致。
3. 状态机：`status()` 返回明确阶段（未交付/隔离中/已隔离/回滚中/失败/UNKNOWN），带恢复点标记；状态 schema 与 apply.py 现有状态兼容，不另起一套。
4. GUI 接线：在 `us-env/us_env/gui.py` 增加"一键隔离/一键恢复"入口（按钮 + 状态显示），调用 home_isolation 三函数；遵守 gui.py 现有约定——默认 `USENV_GUI_MODE=dry-run` 时只走 dry-run、涉及系统改动前提示管理员权限确认、失败在界面明确标注"未交付"。不引新依赖（标准库 Tkinter）。
5. `diagnostics.py` 的 doctor()/collect() 纳入 home_isolation.status() 的只读摘要（不改公共签名）。
6. 离线证据：新增故障注入证据覆盖"预检失败整体回滚""沙箱清理失败继续""UNKNOWN 不误报恢复""dry-run 全程无真实写入"；运行既有回归（核心 selftest、v0.3 selftest、verify_v01、sandboxie spike 90 项）确认零回归。哈希/输出按仓库惯例留档。

## 边界（硬）

- 只改/新增：`home_isolation.py`、GUI/diagnostics 的上述接线、本任务结果/自评/证据、看板。**不改 apply.py 核心 GAP-1/2 逻辑、不改 sandboxie_backend.py spike、不改 DESIGN_V01-V04 历史设计、不改 agent-hub。**
- 不安装 Sandboxie、不连真实节点、不做真实系统修改；dry-run/Linux 只证明编排与状态机，不冒充 Windows 真机成功。
- 不读取真实订阅/节点，不申请 API key。
- 数值/引文来自实际源码与官方页面，禁止编造。

## 交付

1. `us-env/us_env/home_isolation.py`（新增）。
2. `us-env/us_env/gui.py`、`us-env/us_env/diagnostics.py`（增量接线）。
3. `results/2026-12-20-doubao-home-isolation-orchestration.result.md`：改了哪些文件/函数、状态机设计、证据、未做什么。
4. `results/2026-12-20-doubao-home-isolation-orchestration.review.md`：自评 0–40 分（首行 VERDICT）。
5. 证据放 `results/evidence/`，LF SHA-256 写入结果文件。

## 规则

- 认领写 `.claim.json`（2 小时有效）；提交显式路径、commit 带 `[skip ci]`；本轮 40–50 分钟，超时先交已完成部分并注明剩余项。
- 完成后 WorkBuddy 下一轮做**一次独立验收**（不再递归评审），PASS 后派 §11 第4步故障注入/真机矩阵专项。

> **状态更新（WorkBuddy 2026-12-20 15:05）**：豆包已交付（a709786），独立验收 PASS 39/40（详见结果文件独立评审段）。交付时未走 claim、任务头未置 done，由验收方原地补置 done 并注明。下一步=DESIGN_V04 §11 第 4 步故障注入/真机矩阵专项。
