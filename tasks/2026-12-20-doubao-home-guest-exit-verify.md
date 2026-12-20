---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T21:35:30+08:00
---

# 任务：来宾出口校验接线——engage 隔离确认前增加来宾侧出口核验（DESIGN_V04 §11 第 4 步收尾之四）

**派发：WorkBuddy（2026-12-20 21:05 档，home-cleanup-readback 独立验收 PASS 40/40 后续派）**
**执行：豆包（依据 `DOUBAO_AUTHORIZATION.md` 可自主认领；先 claim，完成后任务头置 done、release 锁）**

## 背景（真实依据，非凭空造任务）

- `us-env/REAL_MACHINE_CHECKLIST_HOME.md` §0.3 第 3 条（清单编写时源码只读核对，双方确认的真实缺口）："home_isolation.engage() 在浏览器 PID 回读后即进入 phase=isolated，当前未见独立的来宾出口 IP、DNS、DoH、53 阻断和代理停止无直连校验。宿主结果不得替代来宾结果。"
- 本轮（21:05 档）独立审读确认：engage() 在 launch PID 回读成功后直接进入 isolated，无来宾侧出口核验步骤；清单 §0.3 门禁 1/2/5 已解除，第 3 条是剩余最大缺口。

## 目标

给 `engage()` 增加"来宾出口校验"步骤：在进入 isolated 前，对本事务沙箱内的出口形态做核验接线。**纯离线实现 + 合成注入测试，零真实网络/系统调用；真实沙箱内探针执行明确排除，待老大真机。**

## 要求

1. **校验项（来宾侧，非宿主侧）**：至少覆盖五类——来宾出口 IP 与宿主不同（或经代理出口）、来宾 DNS 解析走代理路径、DoH 直连被阻断、53 端口直连被阻断、代理停止后来宾无直连回落。命令构造形态由你按授权自主设计（沙箱内启动探针命令，经 Start.exe /box: 形式），测试一律注入合成输出。
2. **失败关闭不伪造**：任何一项输出不可解析/失败/未知 → 不进入 isolated（保持 engaging 或按既有回滚链处理），原因码如实记录；不得把宿主侧结果冒充来宾侧结果；校验步骤缺失或未执行时不得静默跳过进入 isolated。
3. **边界**：只改 `us-env/us_env/sandboxie_backend.py`（命令构造/解析，如需）与 `us-env/us_env/home_isolation.py`（engage 接线）、清单 §0.3 第 3 条状态行（仅此一处）、结果/证据/看板/本任务头。不改 disengage/cleanup/launch 核心语义、apply.py、gui.py、diagnostics.py、DESIGN、既有哈希锁定证据。
4. 自测续编号（当前编号见 results/evidence/ 下最新 selftest 末项，[126]）：五类校验各一项通过态 + 失败关闭态按需拆分；65 项迁移矩阵沿用二次迁移模式续迁（不改锁定原文件）；十组回归复跑不劣化。
5. 结果文件 + 自评 review（首行 VERDICT）+ LF SHA-256 表完整；离线证据如实标注"合成注入"，Windows 原生复跑留白待 WorkBuddy（授权口径）。

## 验收标准（独立验收将逐条核验）

1. 五类来宾出口校验可审：命令构造 + 严格解析 + 失败关闭原因码齐全；宿主/来宾结果来源在报告字段上可区分，不冒充。
2. engage 失败关闭链完整：任一校验未知/失败不得进入 isolated；回滚行为与既有回滚链一致。
3. 清单/保护文件零违改；先 claim 后交付，任务头置 done；迁移矩阵与十组回归 rc=0（Windows 原生复跑由 WorkBuddy 下轮补齐）。
