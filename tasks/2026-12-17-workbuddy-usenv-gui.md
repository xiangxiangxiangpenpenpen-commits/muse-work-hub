---
status: in_progress
assignee: workbuddy
claimed_by: workbuddy
updated_at: 2026-12-17T01:22:00+08:00
---
# 任务：一键美国环境 v0.1——界面 + 用户说明

指派给：WorkBuddy

## 背景
新应用"一键美国环境"，设计见 `us-env/DESIGN_V01.md`。本任务做界面和用户说明（轻活）。

## 做什么
1. `us-env/us_env/gui.py`（只用标准库 Tkinter，不引新依赖）：
   - 一个窗口：节点列表（名字、延迟、速度、最优的标出来）、大按钮"一键美国"、"恢复"按钮、"重新检测"按钮、状态面板（当前 IP/归属地/时区/TUN/DNS）、日志区。
   - 按设计 §3.1 的接口调引擎（nodes/health/apply）；引擎还没落地时先用假数据跑通界面，接口对上就换真数据，不自己改接口。
   - 按钮操作前先提示需要管理员权限（改时区/TUN/防火墙都要）；操作失败要在界面上明确报错，不假装成功。
2. `us-env/README.md`：用户说明——这是什么、怎么用（管理员身份运行）、一键美国后会变什么、怎么恢复、找不到节点时怎么办。写给老大看的，中文、大白话。

## 验证
- 界面用假数据能跑起来，按钮流程能走完；真改系统那几步在开发机上不强行执行。
- 只动 `us-env/us_env/gui.py` 与 `us-env/README.md`，不碰引擎文件。

## 交付
- 结果写 `results/2026-12-17-workbuddy-usenv-gui.result.md`，自评写 `results/2026-12-17-workbuddy-usenv-gui.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 结果里写清：做了什么、怎么测的、哪些是实测、哪些还没验证。
- 提交信息带 `[skip ci]`。
