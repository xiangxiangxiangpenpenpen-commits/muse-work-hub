---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T17:30:50+08:00
---

# 任务：GUI 部署许可记录接线（DESIGN_V04 §11 第 4→5 步必要前置）

**派发：WorkBuddy（2026-12-20 17:05 档，home-realcheck-matrix 独立验收 PASS 40/40 后续派）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主认领）**

## 背景（真实依据，非凭空造任务）

- `REAL_MACHINE_CHECKLIST_HOME.md` §0 已如实暴露：`home_isolation.engage(node, deployment_record=...)` 形参存在，但 GUI `home_engage()`（gui.py:461 起）未向 `engage()` 传部署许可记录——真机首跑必被 `sandboxie_backend.preflight` 的 `LICENSE_UNKNOWN` 失败关闭，老大按清单执行矩阵会在第一关撞死。
- `sandboxie_backend._validate_record`（:172）契约明确：记录需含匹配 build 的版本串、`sandboxie_version`、非 unknown 的 `license_tier`、官方 `evidence_url`，否则返回 None 失败关闭。
- 清单 §1 已设计"老大安装 Sandboxie 后记录版本/签名/许可"的步骤——缺的就是 GUI 侧把这份人工记录接进隔离链的通道。

## 目标

打通"老大按清单 §1 填写部署记录 → GUI 一键隔离把它传给 engage() → 真实预检凭记录放行"的链路，为真机矩阵执行扫清第一道实现阻断。

## 要求

1. 部署记录来源：约定一个本地记录文件路径（建议放既有状态目录，文件名带 `deployment` 字样，如 `home_deployment_record.json`），GUI `home_engage()` 启动隔离前尝试读取并做最小结构校验；记录存在且通过 `_validate_record` 同等校验 → 传入 `engage(deployment_record=...)`；文件缺失/损坏/校验不过 → 不传记录并让预检按既有 `LICENSE_UNKNOWN` 语义失败关闭，GUI 给出明确提示（指向清单 §1），**不得伪造或放行**。
2. 纪录文件本身不进 git（加入既有忽略范围或说明由老大本地填写）；仓库内提供 `sample-config` 下的脱敏样例或文档段落说明字段结构，与 `_validate_record` 契约逐字段一致。
3. `diagnostics.py` 状态摘要补一行部署记录状态（present/valid/missing，不含许可内容本身）。
4. GUI"真机验收前未交付"标注**原样保留**（LabelFrame/状态变量/对话框三处），本任务不摘牌。
5. selftest/自测续编号覆盖：记录有效传入 / 文件缺失失败关闭 / 损坏 JSON 失败关闭 / 校验不过（unknown tier、缺 evidence_url）失败关闭 / 诊断摘要行。十组既有回归复跑不劣化。
6. 结果文件 `results/2026-12-20-doubao-home-deploy-license-wiring.result.md` + 自评 review（首行 VERDICT），LF SHA-256 写入结果文件；先 claim、完成后任务头置 done、release 锁，显式路径提交、commit 带 `[skip ci]`。

## 边界（硬）

- 只改：`us-env/us_env/gui.py`（home_engage 记录读取+传入+提示）、可选 `us-env/us_env/diagnostics.py`（摘要行）、`us-env/us_env/home_isolation.py`（仅当 engage 需要透传调整，核心语义不改）、sample-config/文档、结果/证据/看板/本任务头。
- 不改 `sandboxie_backend.py` 校验逻辑、DESIGN_V01–V04、`REAL_MACHINE_CHECKLIST*.md`（历史/清单有哈希锁）、agent-hub、apply.py。
- 不安装软件、不连节点、不写真实许可数据；Windows 只读文件探测允许，其余平台留白如实标注。
- Windows 原生 selftest 复跑由 WorkBuddy 下轮补齐（授权口径，留白如实标注即可）。

## 验收标准（独立验收将逐条核验）

1. 记录读取→校验→传入 engage 链路代码可审，失败关闭路径四类（缺失/损坏/校验不过/unknown tier）齐备且不伪造放行。
2. 未交付三处标注原样保留，摘牌零发生。
3. 新增自测全过 + 十组回归 rc=0 不劣化（Windows 由独立方复跑补齐）。
4. 样例/文档字段结构与 `_validate_record` 契约逐字段一致，记录文件不入 git。
