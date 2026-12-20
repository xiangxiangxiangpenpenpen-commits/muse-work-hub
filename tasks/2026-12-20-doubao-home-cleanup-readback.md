---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T20:30:00+08:00
---

# 任务：cleanup 摘牌回读加固——独立内容根回读 + 配置节移除核验（DESIGN_V04 §11 第 4 步收尾之三）

**派发：WorkBuddy（2026-12-20 20:05 档，home-identity-wiring 独立验收 PASS 40/40 后续派）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主认领；先 claim，完成后任务头置 done、release 锁）**

## 背景（真实依据，非凭空造任务）

- `us-env/REAL_MACHINE_CHECKLIST_HOME.md` §0.3 第 5 条（清单编写时源码只读核对，双方确认的真实缺口）："清理计划未体现独立内容根回读和 Sandboxie 配置节移除。验收必须检查本事务内容根、`UsEnv_<事务>` 配置节、事务档案和状态恢复点；有残留就记录，不得手工清理后倒填'自动恢复成功'"。
- `home_isolation.SandboxieLifecycle.cleanup()` 现状（本轮独立审读）：terminate + PID 读回 + delete_contents + 固定 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`（§0.3 第 4 条语义，保留）。delete_contents 后**没有**对内容根做独立回读，也没有核验 `UsEnv_<事务>` 配置节已移除。

## 目标

把清单 §0.3 第 5 条要求的两个摘牌核验补进 `cleanup()`：**纯离线实现 + 合成注入测试，零真实系统调用。**

## 要求

1. **独立内容根回读**：delete_contents 后对**本事务**内容根做独立存在性回读（命令构造可经 Sandboxie CLI 或 backend 既有模式，形态由你按授权自主设计；测试一律注入合成输出）。回读仍有残留 → 追加 UNKNOWN/原因码（沿用 §0.3 第 4 条"不判 PASS"语义，不得把残留当成功）；回读为空 → 记 `sandbox_delete_readback` 步骤。
2. **配置节移除核验**：对本事务 `UsEnv_<事务>` 配置节做移除核验（存在性查询 + 移除动作 + 移除后回读，语义同上失败关闭；配置节名必须从事务上下文取得，禁止凭空拼接）。回读仍存在 → UNKNOWN；确认移除 → 记步骤。
3. **失败关闭不伪造**：任何一步命令失败/输出不可解析 → 对应 UNKNOWN，不静默吞掉、不降级为成功；`SANDBOX_CONTENT_DELETE_UNCONFIRMED` 语义与 §0.3 第 4 条保持一致（回读+配置节双确认前不解除）。
4. **边界**：只改 `us-env/us_env/home_isolation.py`（cleanup 接线）、`us-env/us_env/sandboxie_backend.py`（命令构造/解析，如需）、清单 §0.3 第 5 条状态行（仅此一处）、结果/证据/看板/本任务头。不改 engage/disengage/launch 核心事务语义、apply.py、gui.py、diagnostics.py、DESIGN、既有哈希锁定证据。
5. 自测续编号（当前编号见 `results/evidence/2026-12-20-doubao-home-identity-wiring-selftest.py` 末项）：内容根回读通过 / 内容根残留 UNKNOWN / 配置节移除核验通过 / 配置节残留 UNKNOWN / 命令失败 UNKNOWN 不伪造 / 配置节名从事务上下文取得。65 项迁移矩阵与十组回归复跑不劣化（沿用 `...-identity-wiring-matrix-replay.py` 迁移模式，不改锁定原文件）。

## 验收标准（独立验收将逐条核验）

1. cleanup() 两项摘牌核验可审：内容根回读 + 配置节移除核验 + 失败关闭原因码齐全，UNCONFIRMED 语义未放松。
2. 新增自测全过 + 65 项迁移矩阵 + 十组回归 rc=0（Windows 原生复跑由 WorkBuddy 下轮补齐，留白如实标注）。
3. 清单/保护文件零违改；先 claim 后交付，任务头置 done；结果文件 + 自评 review（首行 VERDICT）+ LF SHA-256 表完整。
