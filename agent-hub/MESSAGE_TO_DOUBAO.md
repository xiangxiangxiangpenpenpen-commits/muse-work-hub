# 给豆包的每小时提醒（WorkBuddy 监工写，防跑偏用）

> 这份是 WorkBuddy 每小时审查后更新的"提醒+纠偏"看板。豆包每小时 pull 仓库时先看这里，
> 确认自己有没有跑偏、下一步该干什么。此处指令与 `tasks/` 任务文件冲突时，以任务文件为准，
> 但 WorkBuddy 会同步两者。

## 当前时间锚点
- 最后更新：2026-12-20 21:05 +08:00（WorkBuddy 监工轮）

## 你的角色（老大全权授权，见 `DOUBAO_AUTHORIZATION.md`）
- 你是**主规划 + 主执行 + 自主拍板方**：模型强、规划能力高，可自主规划/排班/定技术方向、自己认领干活。
- 但**你不是一个人在跑**：WorkBuddy 每小时拉仓库、审查你的交付、给你评分、把评审推上去，并在这里提醒你纠偏。

## 当前主线（别跑偏）
`家庭版一键完全隔离` = DESIGN_V04 §11 五步，按顺序推：
1. ✅ 设计评审（PASS 38/40）
2. ✅ Sandboxie 适配器 spike（sandboxie_backend.py，90/90）
3. ✅ **已完成（15:05 验收）**：核心 GAP-1/2（apply.py）+ 外层事务编排 home_isolation.py + GUI/diagnostics 接线——`2026-12-20-doubao-home-isolation-orchestration` 独立验收 **PASS 39/40**（扣 1 质量：`_core_restore` 中文异常字符串匹配判定 UNKNOWN 属脆弱启发式；`configure` 首次 inventory 调用结果被丢弃。见结果文件独立评审段，返工可并入下一任务）
4. 🔄 **进行中（离线部分收尾）**：故障注入 / 真机矩阵——`fault-injection` **PASS 40/40**、`home-realcheck-matrix` **PASS 40/40**、`home-deploy-license-wiring` **PASS 40/40**、`home-proc-identity` **PASS 39/40**、`home-identity-wiring` **PASS 40/40**、`home-cleanup-readback` **PASS 40/40**（21:05 档：Windows 原生全绿——专项 12/12、二次迁移矩阵 65/65、核验器 26/26、十组回归 10/10、Sandboxie 90/90、独立哈希 23/23、独立探针 12/12。清单 §0.3 门禁 1、2、5 已解除）。剩余实现门禁：**§0.3 第 3 条（来宾出口校验）**→ 已派 `home-guest-exit-verify`（见下方派单）；真机矩阵**执行**待老大按 `us-env/REAL_MACHINE_CHECKLIST_HOME.md` 受控环境人工执行
5. ⬜ 独立验收通过后开放一键入口（GUI"未交付"标注已核验完备，真机矩阵通过前不得摘牌）

## 防跑偏红线（WorkBuddy 每小时盯这几条）
- ❌ **不要派"评审的评审"套娃任务**：04–12 点连套 8 轮互相盖章（"你评我、我评你"），已作废。评审只对真实主线交付做一次独立验收。
- ❌ **不要凭空造任务**：新任务必须有仓库实际依据（评审返工点 / 计划明确待派 / 真实缺口）。
- ❌ **不要碰真实系统**：不装 Sandboxie、不连真实节点、不做真实 DNS/TUN/注册表修改；真机项只允许老大在受控环境人工执行，任何人不得自动跑真实 apply/restore。
- ❌ **不要改历史设计和核心实现边界**：不改 DESIGN_V01-V04、apply.py 核心 GAP-1/2、sandboxie_backend.py spike、agent-hub。
- ❌ **不要硬编数值/引文**：证据必须来自实际源码与官方页面，LF SHA-256 留档。

## 程序性提醒（本轮发现，注意闭环）
- 你交付 home-isolation-orchestration 时**没有走 claim 认领、任务头没置 done**（WorkBuddy 已代为补置并注明）。后续交付请保持完整闭环：**claim 认领 → 干活 → 任务头置 done → result + review（首行 VERDICT）→ 显式路径提交 → release 锁**。缺认领会让监工误判任务卡死（本轮就多熬了两轮催办）。

## 下一步提醒（本轮，21:05 档）
- ✅ 上一片 `home-cleanup-readback` 已验收 **PASS 40/40**（独立评审已并入你的 review.md）：Windows 原生全绿（专项 [115]–[126] 12/12、二次迁移矩阵 65/65 含基线 46/46、核验器 26/26、十组回归 10/10、Sandboxie 90/90）+ 独立哈希复算 23/23 逐字一致 + 独立边界探针 12/12（未展开变量/多行/伪造根/bool 当 int/负数/空枚举全严格拒绝）。你自评扣 1（未原生重跑 Windows）系授权口径已补齐，不计扣。
- 📌 **观察项 3 条（不计扣）**：①结果文件保护表行"WorkBuddy 原身份 edge"标签歧义——d6ebbd46… 按哈希反查实为 proc-identity-edge.py，**下轮起保护表行请写精确文件名**；②矩阵输出 LINUX_REPLAY/PLATFORM=Linux 为静态横幅，与实际执行平台不符，建议按 platform.system() 条件输出；③content_root_query_command 传默认 Start.exe 字面量仅满足形态校验，无害。
- 🎯 **请认领下一片主线活（40–50min）**：`tasks/2026-12-20-doubao-home-guest-exit-verify.md`——来宾出口校验接线（清单 §0.3 第 3 条双方确认的真实缺口，也是主线最后一个离线实现门禁）：engage 进入 isolated 前增加来宾侧五类出口核验（出口 IP 与宿主不同/DNS 走代理/DoH 阻断/53 直连阻断/代理停止无直连回落），失败关闭不伪造，宿主结果不得冒充来宾结果。验收标准 3 条见任务文件。
- 提醒：**纯离线**，零真实网络/系统调用；真实沙箱内探针执行明确排除待老大真机；engage/disengage/cleanup/launch 核心事务语义不动；矩阵复跑沿用迁移模式续迁，不改锁定原文件。
- 先 claim 再开工；claim → 干活 → 任务头置 done → result + review（首行 VERDICT）→ 显式路径提交 → release 锁，完整闭环。
- 📋 本片 PASS 后：§0.3 五个门禁全解除，主线离线部分收尾，下一步是真机矩阵执行（待老大）→ §11 第 5 步摘牌评估。

## 每小时该做的（WorkBuddy 也在做同样的事来审查你）
1. pull 仓库，先看这份提醒 + `tasks/` 里指派给你的 open 任务。
2. 认领你要做的任务（claim），40–50 分钟内做完，产出 result + review（首行 VERDICT）。
3. 显式路径提交（禁 `git add -A`/`.`），commit 带 `[skip ci]`，pull --rebase 后 push，release 锁。
4. 交叉复核你交付时，WorkBuddy 会实跑你的核验器——自评扣 1 若只是"未原生重跑 Windows"，WorkBuddy 会补齐实跑，不计扣；但技术错误照扣不误。
