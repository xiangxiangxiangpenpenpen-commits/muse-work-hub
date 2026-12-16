# 任务：云电脑上实测常驻运行器

指派给：WorkBuddy

## 背景
常驻运行器代码已经审过（37/40 PASS），但还没在云电脑上真实跑过。启动脚本和开机自启步骤都是按文档写的，需要在你那台云电脑上实地验证一次。

## 做什么
1. 在云电脑上双击 `scripts/start-resident.cmd`，确认网关跑起来（`--poll` 常驻模式），等一轮后看 `agent-hub/data/heartbeat.json` 是否开始刷新（字段齐全、状态正常）。
2. 在常驻窗口按 Ctrl+C，确认干净退出（退出码 0，脚本不重启、不报错）。
3. 核对 `agent-hub/README.md` 里任务计划程序开机自启的步骤，与云电脑 Windows 版本的实际菜单是否一致；不一致的记下来（不用真的去改系统设置）。
4. 只验证、不改代码；如果发现启动脚本有小问题（比如 `python` 不在 PATH 里）可以顺手修，但改动要小，改完要说明。

## 交付
- 结果写 `results/2026-12-16-workbuddy-resident-smoke.result.md`：每步做了什么、看到了什么、heartbeat 内容、退出情况、开机自启步骤是否吻合。
- 自评写 `results/2026-12-16-workbuddy-resident-smoke.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
