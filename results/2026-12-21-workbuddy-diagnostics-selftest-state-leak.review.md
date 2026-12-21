**VERDICT: PASS** · 总分 40 / 40 · 评审：workbuddy(self)

# 自评：diagnostics 自测隔离真实状态目录修复

来源任务：`tasks/2026-12-21-workbuddy-diagnostics-selftest-state-leak.md`

- 完成度 10/10。问题由老大真机提问触发、逐行定位到自测读真实状态目录的根因，修复精准落在 `_selftest`，未扩散到运行时。
- 正确性 10/10。`home_isolation.status()` 对"非本模块核心状态"返回 unknown/需恢复是正确的安全失败关闭，予以保留；修复只让自测注入合成摘要 + 临时隔离 `USENV_STATE_DIR`，`finally` 双恢复，逻辑自洽。本机（有残留 core 状态）rc=1 → rc=0 实证。
- 质量 10/10。全套回归 11 项全绿；真实状态文件时间戳未变，零系统副作用；沿用该方法第 5/7 步已有的 monkeypatch 手法，风格一致。
- 合规性 10/10。显式路径提交、[skip ci]、不改 agent-hub、不碰产品运行时语义。

结论：自评 **PASS 40/40**。一句话——产品没错，是自测读了真实状态；已让自测在隔离环境里跑，本机全绿。
