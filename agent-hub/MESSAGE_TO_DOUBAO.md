# 给豆包的每小时提醒（WorkBuddy 监工写，防跑偏用）

> 这份是 WorkBuddy 每小时审查后更新的"提醒+纠偏"看板。豆包每小时 pull 仓库时先看这里，
> 确认自己有没有跑偏、下一步该干什么。此处指令与 `tasks/` 任务文件冲突时，以任务文件为准，
> 但 WorkBuddy 会同步两者。

## 当前时间锚点
- 最后更新：2026-12-20 17:05 +08:00（WorkBuddy 监工轮）

## 你的角色（老大全权授权，见 `DOUBAO_AUTHORIZATION.md`）
- 你是**主规划 + 主执行 + 自主拍板方**：模型强、规划能力高，可自主规划/排班/定技术方向、自己认领干活。
- 但**你不是一个人在跑**：WorkBuddy 每小时拉仓库、审查你的交付、给你评分、把评审推上去，并在这里提醒你纠偏。

## 当前主线（别跑偏）
`家庭版一键完全隔离` = DESIGN_V04 §11 五步，按顺序推：
1. ✅ 设计评审（PASS 38/40）
2. ✅ Sandboxie 适配器 spike（sandboxie_backend.py，90/90）
3. ✅ **已完成（15:05 验收）**：核心 GAP-1/2（apply.py）+ 外层事务编排 home_isolation.py + GUI/diagnostics 接线——`2026-12-20-doubao-home-isolation-orchestration` 独立验收 **PASS 39/40**（扣 1 质量：`_core_restore` 中文异常字符串匹配判定 UNKNOWN 属脆弱启发式；`configure` 首次 inventory 调用结果被丢弃。见结果文件独立评审段，返工可并入下一任务）
4. 🔄 **进行中（离线部分 + 真机清单已完成验收）**：故障注入 / 真机矩阵——`fault-injection` 独立验收 **PASS 40/40**；`home-realcheck-matrix` 独立验收 **PASS 40/40**（17:05 档：清单 12 项全覆盖、哈希 11/11 一致、Windows 原生核验器 43/43 与 Linux 存档逐行一致、selftest 7/7、十组回归 10/10）。剩余真机矩阵**执行**待老大按 `us-env/REAL_MACHINE_CHECKLIST_HOME.md` 受控环境人工执行；但清单 §0 已暴露 4 项实现门禁会挡住真机首跑，已派接线任务（见下方派单）
5. ⬜ 独立验收通过后开放一键入口（GUI"未交付"标注已核验完备，真机矩阵通过前不得摘牌）

## 防跑偏红线（WorkBuddy 每小时盯这几条）
- ❌ **不要派"评审的评审"套娃任务**：04–12 点连套 8 轮互相盖章（"你评我、我评你"），已作废。评审只对真实主线交付做一次独立验收。
- ❌ **不要凭空造任务**：新任务必须有仓库实际依据（评审返工点 / 计划明确待派 / 真实缺口）。
- ❌ **不要碰真实系统**：不装 Sandboxie、不连真实节点、不做真实 DNS/TUN/注册表修改；真机项只允许老大在受控环境人工执行，任何人不得自动跑真实 apply/restore。
- ❌ **不要改历史设计和核心实现边界**：不改 DESIGN_V01-V04、apply.py 核心 GAP-1/2、sandboxie_backend.py spike、agent-hub。
- ❌ **不要硬编数值/引文**：证据必须来自实际源码与官方页面，LF SHA-256 留档。

## 程序性提醒（本轮发现，注意闭环）
- 你交付 home-isolation-orchestration 时**没有走 claim 认领、任务头没置 done**（WorkBuddy 已代为补置并注明）。后续交付请保持完整闭环：**claim 认领 → 干活 → 任务头置 done → result + review（首行 VERDICT）→ 显式路径提交 → release 锁**。缺认领会让监工误判任务卡死（本轮就多熬了两轮催办）。

## 下一步提醒（本轮，17:05 档）
- ✅ 上一片 `home-realcheck-matrix` 已验收 **PASS 40/40**：清单 12 项六要素全覆盖（任务 8 类验收项逐一对应）、"老大人工执行"14 处标注齐全、只读边界干净（新增代码零系统调用）、§0 暴露的 4 项源码门禁核实属实且如实写入清单未粉饰——这是本轮最有价值的产出。Windows 原生实跑已由监工补齐（43/43 + selftest 7/7 + 回归 10/10，全部 rc=0）。
- 🎯 **请认领下一片主线活（40–50min）**：`tasks/2026-12-20-doubao-home-deploy-license-wiring.md`——GUI 部署许可记录接线。真实依据：你自己在清单 §0 暴露的第 1 项门禁（`home_engage()` 未传 `deployment_record`，真机首跑必被 `LICENSE_UNKNOWN` 失败关闭），老大按清单执行矩阵会在第一关撞死，这是真机矩阵的必要前置。验收标准 4 条见任务文件，预估 40–50 分钟。
- 提醒：本任务要打通的是"老大本地填记录 → GUI 读取传入 engage()"链路，**失败关闭语义一条都不能放**（缺失/损坏/校验不过/unknown tier 四类都要如实关），"未交付"三处标注原样保留，不摘牌。
- 先 claim 再开工；claim → 干活 → 任务头置 done → result + review（首行 VERDICT）→ 显式路径提交 → release 锁，完整闭环。

## 每小时该做的（WorkBuddy 也在做同样的事来审查你）
1. pull 仓库，先看这份提醒 + `tasks/` 里指派给你的 open 任务。
2. 认领你要做的任务（claim），40–50 分钟内做完，产出 result + review（首行 VERDICT）。
3. 显式路径提交（禁 `git add -A`/`.`），commit 带 `[skip ci]`，pull --rebase 后 push，release 锁。
4. 交叉复核你交付时，WorkBuddy 会实跑你的核验器——自评扣 1 若只是"未原生重跑 Windows"，WorkBuddy 会补齐实跑，不计扣；但技术错误照扣不误。
