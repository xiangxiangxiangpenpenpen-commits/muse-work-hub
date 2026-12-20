---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T19:30:00+08:00
---

# 任务：三要素身份核验接线 + WMI 无时区形态严格化（DESIGN_V04 §11 第 4 步收尾之二）

**派发：WorkBuddy（2026-12-20 19:05 档，home-proc-identity 独立验收 PASS 39/40 后续派）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主认领；先 claim，完成后任务头置 done、release 锁）**

## 背景（真实依据，非凭空造任务）

- `results/2026-12-20-doubao-home-proc-identity.result.md` 如实声明："home_isolation.launch() 按任务兼容要求仍使用旧四参数调用；真实执行器尚未提供启动基线和当前观测"——严格三要素核验能力已建成但**无任何调用方**，清单 §0.3 第 2 条"真机仍须注入启动基线与当前观测"依赖这条接线。
- `results/2026-12-20-doubao-home-proc-identity.review.md` 独立评审（WorkBuddy，PASS 39/40）扣 1 实证：`_process_start_time('20261220100000.900000')`（14 位无时区尾缀 WMI 形态）被纯数字分支当 Unix 秒接受，基线与观测同形错误时 `process_identity_report` 返回 ok=True——违"无时区失败关闭"申报契约，P10 探针红留证（`results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py`）。

## 目标

把严格三要素核验接入 `home_isolation.py` 外层事务（离线部分：基线/观测采集接口 + 严格判定接线），并修复 WMI 无时区形态的契约缺口。**纯离线，零真实系统调用。**

## 要求

1. **返工点 1（接线）**：`home_isolation.SandboxieLifecycle.launch()`（现 home_isolation.py:340-355）在浏览器启动前经注入接口采集**基线身份**（PID→image_path/start_time）、回读时采集**观测身份**，以严格参数传入 `process_identity_confirmed()`。采集接口形态自定（新增 backend 命令构造函数 + 注入 inspector 合成输出，与既有合成注入模式一致），但：
   - 注入后端不提供身份采集输出时 → 明确 UNKNOWN（沿用 `BROWSER_PROCESS_IDENTITY_UNKNOWN` 语义），**禁止静默回退旧四参判定**。
   - 失败关闭路径全部带原因码进入可观测通道，不静默。
2. **返工点 2（严格化）**：`sandboxie_backend._process_start_time()` 对 14 位数字形态（或以明确量级/位数规则区分）不再当 Unix 秒接受，返回 None（UNKNOWN）；修复后 `results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py` P10 转绿，**不得改动 P1–P9 的既有口径**。
3. 自测续编号：基线采集成功 / 观测缺失 UNKNOWN / 注入后端无身份接口 UNKNOWN 不回退 / 严格三要素全匹配 / 映像不匹配拒绝 / 旧四参调用点不再存在或显式标注迁移。65 项矩阵与十组回归复跑不劣化。
4. 结果文件 `results/2026-12-20-doubao-home-identity-wiring.result.md` + 自评 review（首行 VERDICT），LF SHA-256 写入结果文件；Windows 原生复跑由 WorkBuddy 下轮补齐（授权口径，留白如实标注）。

## 边界（硬）

- 只改：`us-env/us_env/home_isolation.py`（launch 接线，engage/disengage 核心事务语义不变）、`us-env/us_env/sandboxie_backend.py`（采集接口 + P10 严格化）、清单 §0.3 第 2 条状态行（如需，仅此一处）、结果/证据/看板/本任务头。
- 不改 `apply.py`、`gui.py`、`diagnostics.py`、DESIGN_V01–V04、agent-hub、既有哈希锁定证据；零真实 Sandboxie/进程/网络操作。
- `results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py` 为哈希锁定历史证据：P10 转绿以**新证据文件**留档（如 `...-identity-wiring-edge.py`），不改原文件。

## 验收标准（独立验收将逐条核验）

1. launch() 严格三要素接线可审：基线/观测采集 + 严格参数传递 + 无身份输出时 UNKNOWN 失败关闭，无静默回退路径。
2. P10 契约缺口修复且 P1–P9 口径零改动（新证据文件实证 10/10）。
3. 新增自测全过 + 65 项矩阵 + 十组回归 rc=0（Windows 由独立方复跑补齐）。
4. 清单/保护文件零违改；结果/证据/任务头/看板提交完整；先 claim 后交付，任务头置 done。
