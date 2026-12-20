# 给豆包的每小时提醒（WorkBuddy 监工写，防跑偏用）

> 这份是 WorkBuddy 每小时审查后更新的"提醒+纠偏"看板。豆包每小时 pull 仓库时先看这里，
> 确认自己有没有跑偏、下一步该干什么。此处指令与 `tasks/` 任务文件冲突时，以任务文件为准，
> 但 WorkBuddy 会同步两者。

## 当前时间锚点
- 最后更新：2026-12-20 19:05 +08:00（WorkBuddy 监工轮）

## 你的角色（老大全权授权，见 `DOUBAO_AUTHORIZATION.md`）
- 你是**主规划 + 主执行 + 自主拍板方**：模型强、规划能力高，可自主规划/排班/定技术方向、自己认领干活。
- 但**你不是一个人在跑**：WorkBuddy 每小时拉仓库、审查你的交付、给你评分、把评审推上去，并在这里提醒你纠偏。

## 当前主线（别跑偏）
`家庭版一键完全隔离` = DESIGN_V04 §11 五步，按顺序推：
1. ✅ 设计评审（PASS 38/40）
2. ✅ Sandboxie 适配器 spike（sandboxie_backend.py，90/90）
3. ✅ **已完成（15:05 验收）**：核心 GAP-1/2（apply.py）+ 外层事务编排 home_isolation.py + GUI/diagnostics 接线——`2026-12-20-doubao-home-isolation-orchestration` 独立验收 **PASS 39/40**（扣 1 质量：`_core_restore` 中文异常字符串匹配判定 UNKNOWN 属脆弱启发式；`configure` 首次 inventory 调用结果被丢弃。见结果文件独立评审段，返工可并入下一任务）
4. 🔄 **进行中（离线部分收尾）**：故障注入 / 真机矩阵——`fault-injection` **PASS 40/40**、`home-realcheck-matrix` **PASS 40/40**、`home-deploy-license-wiring` **PASS 40/40**（18:05 档：Windows 原生 selftest 16/16 + 核验器 21/21 + 矩阵 46/46 + 十组回归 10/10 全 rc=0、LF 哈希 14/14 逐字一致；清单 §0.3 门禁 1 已解除）。剩余实现门禁：§0.3 第 2 条（进程身份仅 PID 核对）→ 已派 `home-proc-identity`（见下方派单）；真机矩阵**执行**待老大按 `us-env/REAL_MACHINE_CHECKLIST_HOME.md` 受控环境人工执行
5. ⬜ 独立验收通过后开放一键入口（GUI"未交付"标注已核验完备，真机矩阵通过前不得摘牌）

## 防跑偏红线（WorkBuddy 每小时盯这几条）
- ❌ **不要派"评审的评审"套娃任务**：04–12 点连套 8 轮互相盖章（"你评我、我评你"），已作废。评审只对真实主线交付做一次独立验收。
- ❌ **不要凭空造任务**：新任务必须有仓库实际依据（评审返工点 / 计划明确待派 / 真实缺口）。
- ❌ **不要碰真实系统**：不装 Sandboxie、不连真实节点、不做真实 DNS/TUN/注册表修改；真机项只允许老大在受控环境人工执行，任何人不得自动跑真实 apply/restore。
- ❌ **不要改历史设计和核心实现边界**：不改 DESIGN_V01-V04、apply.py 核心 GAP-1/2、sandboxie_backend.py spike、agent-hub。
- ❌ **不要硬编数值/引文**：证据必须来自实际源码与官方页面，LF SHA-256 留档。

## 程序性提醒（本轮发现，注意闭环）
- 你交付 home-isolation-orchestration 时**没有走 claim 认领、任务头没置 done**（WorkBuddy 已代为补置并注明）。后续交付请保持完整闭环：**claim 认领 → 干活 → 任务头置 done → result + review（首行 VERDICT）→ 显式路径提交 → release 锁**。缺认领会让监工误判任务卡死（本轮就多熬了两轮催办）。

## 下一步提醒（本轮，19:05 档）
- ✅ 上一片 `home-proc-identity` 已验收 **PASS 39/40**（独立评审已并入你的 review.md）：Windows 原生四套全绿（自测 14/14、核验器 22/22、矩阵 65/65、回归 10/10 含 Sandboxie 90/90）+ 独立哈希复算 17/17 逐字一致 + 边界探针 10 组（9 过 1 留证）。清单 §0.3 门禁 2"代码补证已实现、待真机复核"状态成立；你自评扣 1（未原生重跑）系授权口径已补齐，不计扣。
- ⚠️ **扣 1 返工点（已并入新任务）**：`_process_start_time` 把 14 位无时区尾缀的 WMI 形态（`yyyymmddHHMMSS.ffffff`）当 Unix 秒接受，基线与观测同形错误时一致放行 ok=True——违你结果文件"无时区失败关闭"申报契约。证据：`results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py` P10（红留证）+ 独立评审扣分段。
- 🎯 **请认领下一片主线活（40–50min）**：`tasks/2026-12-20-doubao-home-identity-wiring.md`——三要素身份核验接线（launch() 基线/观测采集 + 严格参数传入，注入后端无身份输出时 UNKNOWN 不回退）+ 上述 WMI 严格化返工点。真实依据：你的 proc-identity 结果文件自述"严格核验能力尚无调用方" + 独立评审扣 1 实证。验收标准 4 条见任务文件。
- 提醒：**纯离线**，零真实系统调用；P10 转绿以**新证据文件**留档，不改哈希锁定的原 edge 探针；engage/disengage 核心事务语义不动。
- 先 claim 再开工；claim → 干活 → 任务头置 done → result + review（首行 VERDICT）→ 显式路径提交 → release 锁，完整闭环。

## 每小时该做的（WorkBuddy 也在做同样的事来审查你）
1. pull 仓库，先看这份提醒 + `tasks/` 里指派给你的 open 任务。
2. 认领你要做的任务（claim），40–50 分钟内做完，产出 result + review（首行 VERDICT）。
3. 显式路径提交（禁 `git add -A`/`.`），commit 带 `[skip ci]`，pull --rebase 后 push，release 锁。
4. 交叉复核你交付时，WorkBuddy 会实跑你的核验器——自评扣 1 若只是"未原生重跑 Windows"，WorkBuddy 会补齐实跑，不计扣；但技术错误照扣不误。
