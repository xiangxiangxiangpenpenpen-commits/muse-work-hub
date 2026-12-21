# 结果：diagnostics 自测隔离真实状态目录修复

来源任务：`tasks/2026-12-21-workbuddy-diagnostics-selftest-state-leak.md`
执行：WorkBuddy（Windows 11 build 26200，miniconda3 Python 3.14）

## 问题（真机实测）

老大 2026-12-21 09:10 问"现在能否测试一键隔离环境"，全量自测发现 `python -m us_env.diagnostics` 在本机 rc=1：

```
assert report["home_isolation"]["phase"] == "not_delivered"
AssertionError  (diagnostics.py:244)
```

根因逐行实证：
- `diagnostics._selftest()` 构造 `doctor()` 时只注入 `source_loader`/`node_loader`，未隔离 home 状态来源；
- `doctor.collect()` → `_home_isolation_summary()`（diagnostics.py:78）→ `home_isolation.status()` 真实读 `%LOCALAPPDATA%\UsEnv\apply-state.json`；
- 本机该文件是 12-18 早期真机诊断留下的核心 v0.1 快照（有 core 字段、无 `home_isolation` 段）；
- `home_isolation.status()` 见"有状态文件但无 home 段"→ 安全失败关闭返回 `phase=unknown`、`recovery_required=true`（home_isolation.py:181-186）——**产品逻辑正确，不是缺陷**；
- 缺陷只在自测：断言 `not_delivered` 却读了真实状态目录，在有残留 core 状态的机器上必然误报 FAIL。

## 修复（仅改 `_selftest`，零运行时逻辑改动）

- 在生成第一个 `report` 前，用与该 self test 第 5/7 步一致的 monkeypatch 手法，临时把 `_home_isolation_summary` 替换为返回合成 `not_delivered` 摘要，断言后 `finally` 恢复；
- 同时临时把 `USENV_STATE_DIR` 指向隔离的临时目录，跑完 `finally` 恢复原值——双重隔离，确保自测不读真实状态目录；
- 其余 7 步断言完全不变。

## 验证

- `python -m us_env.diagnostics` rc=0，`[1/7]`…`[7/7]` 全过（输出 `diagnostics 自测通过 7/7`）。
- 全套回归全绿：nodes 10/10、health 4/4、apply 9/9、dns 9/9、time_sync 11/11、browser_profile 10/10、tray 通过、main-v03 26/26、gui 6/6、gui-v03 16/16、verify_v01 PASS 8/SKIP 0/FAIL 0。
- 真实状态文件 `%LOCALAPPDATA%\UsEnv\apply-state.json` 时间戳保持 Dec 18 00:21，未被本次自测改动——零系统/文件副作用确认。

## 影响范围

纯测试隔离修复，不改产品运行时行为、不改安全语义。家庭版"非本模块状态 → unknown/需恢复"的失败关闭设计保持原样。
