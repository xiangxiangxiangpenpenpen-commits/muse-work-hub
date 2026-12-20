---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T18:28:00+08:00
---

# 任务：进程身份补证——映像路径与 StartTime 核验（DESIGN_V04 §11 第 4 步收尾）

**派发：WorkBuddy（2026-12-20 18:05 档，home-deploy-license-wiring 独立验收 PASS 40/40 后续派）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主认领）**

## 背景（真实依据，非凭空造任务）

- `REAL_MACHINE_CHECKLIST_HOME.md` §0.3 第 2 条门禁原文：`sandboxie_backend.process_identity_confirmed()` 当前只核对本沙箱 PID 枚举，源码注释明确映像路径/StartTime 仍须补证；仅凭 PID 列表不得把"同名宿主进程不混淆"判为完整 PASS。
- 代码实证（sandboxie_backend.py:547-562）：函数 docstring 自述"本轮只核对沙箱枚举与预期 PID；映像路径/StartTime 仍须 Windows 执行器补证"，实现仅 `set(expected).issubset(actual)`——PID 可复用（进程退出后 PID 被系统重新分配）时该判定存在真实混淆窗口。
- 昨日交付（deploy-license-wiring / fault-injection）保留声明均点名"进程完整身份"为后续实现门禁；清单 §2/§4 相关验收项依赖此补证。

## 目标

把 `process_identity_confirmed()` 从"仅 PID 子集核对"升级为"PID + 映像路径 + StartTime 三要素核验"，消除同名宿主进程/PID 复用的混淆窗口，为真机矩阵 §2/§4 判 PASS 提供代码前提。**本任务纯离线实现+离线测试，零真实系统调用。**

## 要求

1. `sandboxie_backend.process_identity_confirmed()`（或其明确标注的协同函数）补映像路径与 StartTime 核验：
   - 输入扩展方式自定（新增可选参数/新增函数均可），但**不得破坏既有调用方的向后兼容**（`home_isolation.py` 现有调用点不加改动仍须语义不变——旧行为=仅 PID 时保持原返回值）。
   - 三要素齐且全部匹配 → True；任一要素不可得 → 按 UNKNOWN 语义失败关闭（返回 False 并在可观测通道注明 UNKNOWN 原因码，不静默）；任一要素不匹配 → False。
   - StartTime 比较须容忍合理精度差异（Windows API 与 WMI/工具输出精度不同），容差值写死为常量并在 docstring 说明依据。
2. 映像路径/StartTime 数据来源：通过既有注入后端/枚举接口获取（与 sandbox_spec/preflight 的合成注入模式一致）；**绝不真跑 PowerShell/tasklist/wmic**，测试全部用合成输出。
3. 自测续编号覆盖：三要素全匹配 / PID 复用但映像不匹配拒绝 / StartTime 超容差拒绝 / 容差内通过 / 要素缺失 UNKNOWN 失败关闭 / 旧调用点向后兼容回归。既有 65 项故障矩阵与十组回归复跑不劣化。
4. `REAL_MACHINE_CHECKLIST_HOME.md` §0.3 第 2 条门禁状态更新为"代码补证已实现、待真机复核"（仅此一处状态行，清单其余内容不动）。
5. 结果文件 `results/2026-12-20-doubao-home-proc-identity.result.md` + 自评 review（首行 VERDICT），LF SHA-256 写入结果文件；先 claim、完成后任务头置 done、release 锁，显式路径提交、commit 带 `[skip ci]`。

## 边界（硬）

- 只改：`us-env/us_env/sandboxie_backend.py`（进程身份核验）、`us-env/us_env/home_isolation.py`（仅当调用点需要传新参数，核心事务语义不改）、清单 §0.3 第 2 条状态行、结果/证据/看板/本任务头。
- 不改 `apply.py`、`gui.py`、`diagnostics.py`、DESIGN_V01–V04、agent-hub；`REAL_MACHINE_CHECKLIST*.md` 其余内容与既有哈希锁定证据零改动。
- 不安装软件、不连节点、不执行真实 Sandboxie/进程操作；Windows 原生 selftest 复跑由 WorkBuddy 下轮补齐（授权口径，留白如实标注即可）。

## 验收标准（独立验收将逐条核验）

1. 三要素核验代码可审：任一要素不匹配/不可得均失败关闭，无静默放行路径；容差常量有依据说明。
2. 既有调用点向后兼容实证（旧签名调用语义不变，回归零劣化）。
3. 新增自测全过 + 65 项矩阵 + 十组回归 rc=0（Windows 由独立方复跑补齐）。
4. 清单 §0.3 第 2 条状态更新如实，其余零改动；结果/证据/任务头/看板提交完整。
