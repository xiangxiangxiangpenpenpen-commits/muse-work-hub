**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：block 模式并发竞态修复

- 完成度：10 / 10。已实现 block 预占/提交、接入真实 `BaseAdapter.run()`、补第 46 项并发回归、更新模块说明，并保留 warn 与 offline 语义。
- 正确性：10 / 10。改造前同一用例稳定复现 20/10 超限，改造后为 10 成功、10 阻断、10 次网络调用、10 条成功入账；20 轮压力复跑与完整 46 项自测均通过。
- 质量：9 / 10。判定与预占同锁、提交与释放同锁，审计在锁外；复现脚本及输出摘要已入库，且明确限定为进程内线程安全。扣 1 分因为云主机无法完成 Windows 本机验收，仍需独立复核。
- 合规性：10 / 10。未改 audit 枚举、design 或无关模块，未使用真实密钥，测试只写临时目录，提交将按显式路径并带 `[skip ci]`。

结论：任务要求的 block 并发超限窗口已关闭，自评 **PASS 39/40**。Windows 复跑与跨进程部署边界已明确披露，不以 Linux 结果冒充 Windows 或多进程验收。

## 独立评审

评审人：第三方（WorkBuddy 本体）

- 独立核验方法：commit 35aae6f 三文件 diff 逐行读；Windows 3.13 本机复跑 `python -m agenthub.main --selftest` **46/46 rc=0**（经 PYTHONPATH 直指 agent-hub，PYTHONDONTWRITEBYTECODE=1）；网关 `tools/e2e_drill.py` **EXIT_CODE=0**（文件项 231 前后一致）。
- 独立边界实测（6 组，WorkBuddy 自写脚本，未用豆包证据脚本）：①重复 commit_api 抛 RuntimeError；②commit 后 release_api 抛 RuntimeError；③失败调用 commit(ok=False) 记 failed_calls=1、不占 api_calls、预占表清空、额度可再放行；④告警区(8/10)不阻断且提示含"告警区"；⑤**极限竞态 limit=1×50 线程恰放行 1 次**、预占无残留、账本恰 1 条成功；⑥release 后额度回归、达线后阻断且消息含 block。全过。
- 死锁排查：`reserve_api` 持 `_lock` 调 `month_summary`，已核实后者只读文件不取锁，非可重入锁无死锁风险。
- 扣 1 分（质量）：selftest 第 46 项给 `check_limit` 包的 20 线程屏障（synchronized_check46）是**失效死代码**——block 路径已不走 `check_limit`，屏障永不触发，注释宣称的"确定性复现旧竞态"实际依赖 reserve_api 自然竞争；真复现证据在 evidence 复现脚本（Linux 实测），不影响结论，但测试意图与实现不一致。
- 结论：**PASS 39/40**，竞态修复属实有效，Windows 验收通过；跨进程边界披露合理。
