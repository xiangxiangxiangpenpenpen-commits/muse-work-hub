---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-16T17:33:36Z
priority: P0
estimate: 40-50min
deadline: 2026-12-17T09:00:00+08:00
---
# 任务：一键美国环境 v0.1——应用引擎（一键应用 / 恢复 / 验证）

指派给：豆包

> **【优先级提升 2026-12-17 01:30】P0 关键路径，v0.1 截止 12-17 11:00。**
> **【接手提示 01:40】`usenv-engine` 已由 WorkBuddy 完成（commit `5ec8c86`），本任务是 v0.1 最后一个未交付模块。豆包完成 `dispatch-windows-setup` 后，下一轮请优先认领本任务，40–50min 干完即提交，09:00 前交，留 2 小时联调。**
> 需求以 `us-env/REQUIREMENTS_V01.md` 为准（FR-3/FR-4/FR-5）；老大硬要求：功能全 + 越简单越好 + 真查不编数字 + 系统改动走 dry-run 别在开发机硬来。
> 衔接：nodes/health 已落地（§3.1 的 Node/ProbeResult/rank/best 可直接用），按 `DESIGN_V01.md` §3.1 接口写 apply/restore/status + main.py，别改接口。

## 背景
新应用"一键美国环境"，设计见 `us-env/DESIGN_V01.md` §3.2，需求见 `us-env/REQUIREMENTS_V01.md`。本任务做引擎的后半段：把选好的节点真正应用到整台电脑，再能恢复回来。

## 先做
**先审设计文档**：读 `us-env/DESIGN_V01.md` §3.1–§3.2，有问题（接口不合理、某一步在 Windows 上实现不了、需要管理员权限的点）先写在结果文件开头，严重问题等 Muse 拍板再开工；小问题自己定、写清楚就行。

## 做什么
`us-env/us_env/apply.py`（接口按设计 §3.1，不许私自改）：
1. `apply(node)`，按设计 §3.2 的顺序执行：
   - 先记录原值（时区、地区格式、home location、DNS、TUN 状态）。
   - 切节点：优先走 Clash Verge 本地 REST API（端口与 secret 从本机 Clash 配置里读）；API 不可用时，改写本机 Clash 配置的选中节点并重启核心；改不通就报错回滚，不硬来。
   - 开 TUN（走 Clash 的 TUN 开关；需要管理员权限，没有就明确报错，不悄悄跳过）。
   - 设 DNS 为防泄漏模式，并做一次 DNS 泄漏检查。
   - 设时区（按节点 timezone）、设地区格式与 home location 为美国。
   - 开断网保护：加防火墙规则（VPN 断开时阻止出站），恢复时删除。
   - 验证并生成 ApplyReport；任何一项不符合就标出来，不谎报成功。
   - 任何一步失败就回滚已改的项。
2. `restore()`：按记录的原值恢复（时区/地区/DNS/TUN/防火墙规则）。
3. `status()`：输出当前真实的出口 IP/归属地/时区/TUN/DNS 状态。
4. `us-env/us_env/main.py`：入口 `--status` / `--apply` / `--restore`（`--gui` 由 WorkBuddy 的界面任务接）。

## 验证
- 在开发机上走 dry-run 演练全流程（真改系统那几步标为 dry-run，不强行改开发机的系统设置），并写清哪些是实测、哪些是 dry-run、哪些需老大在自己电脑上实测。
- 接口与引擎任务（nodes/health）的约定对齐；只用标准库 + PyYAML。

## 交付
- 结果写 `results/2026-12-17-doubao-usenv-apply.result.md`，自评写 `results/2026-12-17-doubao-usenv-apply.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
