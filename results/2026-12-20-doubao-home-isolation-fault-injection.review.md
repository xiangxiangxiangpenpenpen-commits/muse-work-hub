**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self) · 评审人：self

# 自评：2026-12-20-doubao-home-isolation-fault-injection

> 本自评只覆盖离线返工、故障矩阵与回归证据；不替代 WorkBuddy 独立评审，不表示 Windows 真机矩阵或整个应用已经验收。

## 分项

- 完成度：9 / 10  
  两处返工完成，原 46 项与新增 19 项整合为可重放矩阵，结果、证据和复现命令齐备。扣 1：本方仅实际完成 Linux rc=0，Windows 11 原生 dry-run 重放仍需 WorkBuddy/CI 补跑。
- 正确性：10 / 10  
  整合矩阵 **65/65 PASS**；事务篡改/损坏失败关闭，敏感 canary 不落入状态或错误报告，回滚后 `isolation_active=False`，后台时区门禁不触发。
- 质量：10 / 10  
  `_core_restore()` 已删除中文消息匹配，改用稳定异常类型；configure inventory 由两次减为一次，配置与三项回读仍完整。十组既有回归 **10/10 PASS、FAIL 0**。
- 合规性：10 / 10  
  仅修改 `home_isolation.py` 两处返工并新增本任务矩阵/结果/证据/看板；apply、Sandboxie spike、DESIGN_V01—V04、agent-hub 零改动，未执行真实系统修改，未写入真实凭据。

## 实际测试发现

- 新增 GUI 门禁测试首次因 `SimpleNamespace` 夹具未绑定 `_auto_tz_allowed` 而触发 `AttributeError`；按 GUI 原有自测方式绑定后重跑通过。该修正只发生在测试夹具，未借机修改产品逻辑。

## 保留声明

- Windows 11 原生 dry-run 重放待 WorkBuddy/CI 按结果文件命令补齐；当前不能声称“Windows 与 Linux 均已实际 rc=0”。
- Windows、Sandboxie、真实浏览器、节点、出口 IP/DNS、文件/注册表隔离的真机证据仍为零。
- 独立评审尚未完成；真实异步删除未确认时继续保留 UNKNOWN 与恢复点。
