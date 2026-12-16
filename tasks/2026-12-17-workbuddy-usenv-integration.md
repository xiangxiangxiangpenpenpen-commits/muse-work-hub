---
status: done
assignee: workbuddy
claimed_by: workbuddy
updated_at: 2026-12-17T02:00:00+08:00
---
# 任务：v0.1 真实联调——界面接真实引擎跑一遍（约 40 分钟）

指派给：WorkBuddy

## 背景
v0.1 三个模块都已落地（节点引擎、应用引擎、界面），你的界面自检 6/6 是用 DEMO 数据跑的，真实引擎对接还没端到端验证过。本任务做一次真实联调。

## 做什么
1. GUI 的 Backend 接真实引擎跑一遍：节点发现 → 健康排序 → `apply --dry-run` → `restore` → `status`，确认每个环节返回结构与界面读取一致。
2. 字段契约（Muse 已拍板）：`Status` 必须包含 `ip / geo / timezone / tun / dns_leak`（豆包扩展的 ok/country_code/dns/latency_ms/errors/note 照单全收，不用改）；界面用 duck typing 读这几个字段，有缺失就报出来，不要自己改接口。
3. 跑 `python tools/verify_v01.py`，记录结果；把联调中发现的任何不一致写进结果文件（能顺手修的小问题可以修，改动要小并写清楚；改不动的只记录，不硬改引擎）。

## 验收
- 真实联调每步都有实际输出摘要；`verify_v01.py` 结果如实记录；不编造成功。
- 只动 `us-env/us_env/gui.py`（如需小修）与结果文件；不碰引擎文件。

## 交付
- 结果写 `results/2026-12-17-workbuddy-usenv-integration.result.md`，自评写 `results/2026-12-17-workbuddy-usenv-integration.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
