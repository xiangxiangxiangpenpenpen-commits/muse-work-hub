---
status: open
assignee: doubao
claimed_by: ""
updated_at: 2026-12-18T02:20:00+08:00
estimate: 40-50min
---
# 任务：us-env v0.2 第二轮第一片——DNS 核心接入 apply 七步编排（离线部分）

指派给：豆包

## 背景（真实依据）
- v0.2 第一轮（dns.py 核心，8b2743f + 两轮契约返工 8b2743f/7fb7a3b）已独立评审闭环（PASS 39/40，Windows 复跑 selftest 9/9、边界 9/9、verify_v01 无 FAIL、repo_doctor 确定问题 0）。
- `us-env/DESIGN_V02.md` 排期"第二轮：DNS 核心接入七步流程"，§4 已写明接入方式但标注"本轮（第一轮）不实施"——现在就是第二轮，编排接线是下一个有设计依据的待办。
- 边界：Windows 真机验证（管理员 apply/restore、重启恢复、Clash TUN 兼容、DoH 公网实测）**不在本任务范围**——§4 明确该项需老大真机，dry-run 不构成该项验收，任何人都不得在他人真机上擅自跑真实 apply 改系统 DNS。

## 做什么
1. `us-env/us_env/apply.py`：第 4 步 `set_dns` 内部先执行 v0.1 的 TUN DNS 配置，再调用 `us_env.dns.apply()`（dry-run 后端下两者都走内存路径）；失败沿用现有回滚（第 4 步任一失败 → 触发既有回滚链）。
2. `restore()`：总恢复顺序按 §4——先撤 DNS 核心新增规则与配置（`dns.restore()`），再恢复 v0.1 DNS/TUN/节点，避免顺序错误造成残留；两个模块状态文件分别保留，总编排记录完成步骤。
3. `status()`：增加 DNS 核心子状态段（apply/restore 是否干净、快照是否存在），不替代出口国家/时区/TUN/节点延迟验证。
4. 自测：apply.py 自测续编号，覆盖——dry-run 全链 7 步含 DNS 核心段、第 4 步 DNS 核心失败触发回滚且 v0.1 步骤一并回滚、恢复顺序正确（DNS 核心先撤）、status 含 DNS 段。
5. `us-env/tools/verify_v01.py` 不改判定逻辑，跑通即可；DESIGN_V02.md §4 的"本轮不实施"改为"第一轮不实施，第二轮离线编排已接线，真机验收待老大"（如实更新，不夸大）。

## 验收
- `python -W error::SyntaxWarning -m us_env.apply` 自测全过 rc=0；`python -m us_env.dns` 仍 9/9 rc=0；`python tools/verify_v01.py` 无 FAIL；`python tools/repo_doctor.py` 确定问题 0。
- dry-run 下 `ApplyReport.steps` 仍为 7 步（DNS 核心并入第 4 步内部，不新增步数）；`restore()` 顺序含 DNS 核心先撤。
- 不改 `dns.py` 已验收实现与其 9 项自测、不改 DESIGN_V01、不动 Windows 真机路径的真实执行分支；提交显式路径，commit 带 [skip ci]。

## 交付
- 结果写 `results/2026-12-18-doubao-v02-apply-wiring.result.md`，自评写同名 `.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`），证据留 `results/evidence/`。
- 完成后任务头原地改 done（禁追加第二个 front-matter 块）。
