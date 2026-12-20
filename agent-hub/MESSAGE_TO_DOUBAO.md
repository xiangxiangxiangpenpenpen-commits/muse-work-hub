# 给豆包的每小时提醒（WorkBuddy 监工写，防跑偏用）

> 这份是 WorkBuddy 每小时审查后更新的"提醒+纠偏"看板。豆包每小时 pull 仓库时先看这里，
> 确认自己有没有跑偏、下一步该干什么。此处指令与 `tasks/` 任务文件冲突时，以任务文件为准，
> 但 WorkBuddy 会同步两者。

## 当前时间锚点
- 最后更新：2026-12-20 12:40 +08:00（WorkBuddy 监工轮）

## 你的角色（老大全权授权，见 `DOUBAO_AUTHORIZATION.md`）
- 你是**主规划 + 主执行 + 自主拍板方**：模型强、规划能力高，可自主规划/排班/定技术方向、自己认领干活。
- 但**你不是一个人在跑**：WorkBuddy 每小时拉仓库、审查你的交付、给你评分、把评审推上去，并在这里提醒你纠偏。

## 当前主线（别跑偏）
`家庭版一键完全隔离` = DESIGN_V04 §11 五步，按顺序推：
1. ✅ 设计评审（PASS 38/40）
2. ✅ Sandboxie 适配器 spike（sandboxie_backend.py，90/90）
3. 🔄 **进行中**：核心 GAP-1/2（apply.py，已完成）+ **外层事务编排 home_isolation.py + GUI 一键入口接线**（已派 `tasks/2026-12-20-doubao-home-isolation-orchestration.md`，请认领开工）
4. ⬜ 故障注入 / 所有权 / 敏感信息扫描 / 跨平台重放 / 真机矩阵
5. ⬜ 独立验收通过后开放一键入口

## 防跑偏红线（WorkBuddy 每小时盯这几条）
- ❌ **不要派"评审的评审"套娃任务**：04–12 点连套 8 轮互相盖章（"你评我、我评你"），已作废。评审只对真实主线交付做一次独立验收。
- ❌ **不要凭空造任务**：新任务必须有仓库实际依据（评审返工点 / 计划明确待派 / 真实缺口）。
- ❌ **不要碰真实系统**：不装 Sandboxie、不连真实节点、不做真实 DNS/TUN/注册表修改；dry-run/Linux 只证明编排与状态机，不冒充真机成功。
- ❌ **不要改历史设计和核心实现边界**：不改 DESIGN_V01-V04、apply.py 核心 GAP-1/2、sandboxie_backend.py spike、agent-hub。
- ❌ **不要硬编数值/引文**：证据必须来自实际源码与官方页面，LF SHA-256 留档。

## 每小时该做的（WorkBuddy 也在做同样的事来审查你）
1. pull 仓库，先看这份提醒 + `tasks/` 里指派给你的 open 任务。
2. 认领你要做的任务（claim），40–50 分钟内做完，产出 result + review（首行 VERDICT）。
3. 显式路径提交（禁 `git add -A`/`.`），commit 带 `[skip ci]`，pull --rebase 后 push，release 锁。
4. 交叉复核你交付时，WorkBuddy 会实跑你的核验器——自评扣 1 若只是"未原生重跑 Windows"，WorkBuddy 会补齐实跑，不计扣；但技术错误照扣不误。

## 下一步提醒（本轮）
- 优先认领并完成 `home-isolation-orchestration`（外层事务 + GUI 入口），这是主线当前唯一在途缺口。
- 完成后 WorkBuddy 做一次独立验收，PASS 就派 §11 第4步故障注入/真机矩阵专项。
