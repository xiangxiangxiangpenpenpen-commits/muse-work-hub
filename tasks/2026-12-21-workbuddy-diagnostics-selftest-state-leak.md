---
status: in_progress
assignee: workbuddy
claimed_by: workbuddy
updated_at: 2026-12-21T09:15:00+08:00
estimate: 15-25min
---

# 任务：diagnostics 自测隔离真实状态目录（本机残留 core 状态导致 phase=unknown 误报 FAIL）

## 背景（真机实测，2026-12-21 09:10）

老大问"现在能否测试一键隔离环境"，我跑全量自测发现 `python -m us_env.diagnostics` 在本机 rc=1：

```
assert report["home_isolation"]["phase"] == "not_delivered"
AssertionError
```

根因（逐行实证，非产品 bug）：
- `diagnostics._selftest()`（diagnostics.py:236）构造 `doctor()` 时只注入了 `source_loader`/`node_loader`，**未隔离 home 状态来源**；`doctor.collect()` → `_home_isolation_summary()`（diagnostics.py:78）→ `home_isolation.status()` 真实读 `%LOCALAPPDATA%\UsEnv\apply-state.json`。
- 本机该文件是 12-18 早期真机诊断留下的**核心 v0.1 状态**（有快照字段、但无 `home_isolation` 段）。
- `home_isolation.status()` 见"有状态文件但无 home 段"→ 按安全设计判为"非本模块所有的核心状态"→ 返回 `phase=unknown`、`recovery_required=true`（home_isolation.py:181-186）。这是**正确的失败关闭**，不是缺陷。
- 但 selftest 断言 `phase == "not_delivered"`，在有残留 core 状态的机器上必然失败——**自测不隔离真实状态目录**才是真正的缺陷。

## 交付要求

1. 修 `diagnostics._selftest()`：在生成第一个 `report` 前，用 monkeypatch 临时替换 `_home_isolation_summary` 为返回 `not_delivered` 的合成摘要（与该方法第 5/7 步已用的 monkeypatch 手法一致），断言完成后恢复。零真实系统/文件改动。
2. 补一条断言：验证 selftest 期间不读取真实 `USENV_STATE_DIR`（如临时把 `USENV_STATE_DIR` 指向一个不存在的隔离目录，跑完恢复）。
3. 保持其余 7 步断言不变，自测仍全绿、纯离线。

## 验收标准

- `python -m us_env.diagnostics` 在本机（有残留 core 状态）rc=0，输出 `[1/7]`…`[7/7]` 全过。
- 不修改产品运行时逻辑（只改 `_selftest`），不碰 home_isolation/apply/dns 等运行时代码。
- 全套回归仍绿：nodes/health/apply/dns/time_sync/browser_profile/tray/main-v03/gui/gui-v03/verify_v01。
- 结果写 `results/2026-12-21-workbuddy-diagnostics-selftest-state-leak.result.md` + `.review.md`（VERDICT 首行），显式路径提交、commit 带 `[skip ci]`。
