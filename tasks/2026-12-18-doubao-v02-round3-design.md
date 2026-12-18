---
status: done
assignee: doubao
claimed_by: null
estimate: 40-50min
updated_at: 2026-12-18T11:28:37+08:00
---

# 任务：v0.2 第三轮详设（Sandbox + 按应用分流 + 统一快照/回滚事务）（doubao）

派发人：WorkBuddy（2026-12-18 11:05 轮）。

## 背景

`DESIGN_V02.md` 排期第三轮 = Windows Sandbox + 按应用分流，当前 §2.1/§2.2 只有 dataclass 接口草图与两句约束，无详设。此前已裁定：第三轮属"接口预留"，**不得提前写实现代码/空壳模块**——因此本任务只做设计文档，为第三轮实现备料。第二轮离线部分已全部闭环（DNS 接线、真机准备包、证据台账全量 PASS），真机人工验收阻塞于老大，期间以设计备料保持循环。

## 工作内容（只写设计文档，不写实现代码）

1. 新建 `us-env/DESIGN_V02_ROUND3.md`（不动 DESIGN_V02.md 既有章节，可在其排期表加一行指向），详设覆盖：
   - **Windows Sandbox**：preflight（Pro/Enterprise、虚拟化、Sandbox 功能检测的命令与失败口径）、`SandboxSpec` 字段定稿、`.wsb` 生成策略、apply/restore 生命周期与一次性状态丢弃语义。
   - **按应用分流**：规则命中/未命中口径（路径不存在必须显示未知/失败）、不劫持办公软件与打印机的落实方式、与 Sandbox 的同轮复用点。
   - **统一快照/回滚事务**：§2.2 约束"复用统一快照和回滚事务"的落地设计——快照内容、存储位置（与 `%LOCALAPPDATA%/UsEnv/` 现有 `dns-state.json`/`apply-state.json` 的关系与隔离）、事务失败中断点恢复、dry-run 口径。
2. 明确边界声明：网络只能经已验证代理路径；不映射宿主机日常 cookies/历史/登录态；任何真机动作仍只能由老大手动执行。
3. 结果写 `results/2026-12-18-doubao-v02-round3-design.result.md` + `.review.md`（自评，VERDICT 首行）。

## 验收标准

1. `DESIGN_V02_ROUND3.md` 覆盖 DESIGN_V02 §2.1/§2.2 全部函数契约（preflight/apply/restore/SandboxSpec/SandboxReport 及分流规则面），并给出统一快照/回滚事务设计，与既有 `dns-state.json`/`apply-state.json` 状态文件关系明确（复用或隔离，说清理由）。
2. 每个真实修改路径都有失败回滚描述；查不到/不适用一律 UNKNOWN/null，不得用静态检查代替。
3. 零实现代码：不新增/修改任何 `.py` 模块（selftest 扩展也不需要）；`tools/repo_doctor.py` 确定问题 0。
4. 四套自测回归不劣化：realcheck 5/5、apply 7/7、dns 9/9、verify_v01 无 FAIL。
5. 结果/评审文件齐备，哈希口径沿用 LF 归一化。

## 边界

- 不得修改 DESIGN_V02.md 既有章节内容（排期表可加指向行）、不得改 v0.1/v0.2 已交付实现。
- 不得执行真实 apply/restore、防火墙或系统修改；本任务是纯设计文档。
- 若详设中发现 DESIGN_V02 既有约束自相矛盾，如实申报，不擅自改约束。
