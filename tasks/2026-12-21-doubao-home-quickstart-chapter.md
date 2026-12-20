---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-21T00:25:20+08:00
---

# 任务：家庭版一键隔离用户可见性文档补齐（QUICKSTART 家庭版章节）

## 背景（真实依据，不凭空造）

- 主线离线实现已全部收尾（§0.3 五门禁解除、home-diagnostics-hardening 已 PASS 40/40），§11 第 5 步（开放一键入口）被真机矩阵执行门禁卡住（待老大）。
- **实证缺口**：`us-env/QUICKSTART.md`（2026-12-18 e0e0b13 落地）对家庭版隔离**零覆盖**——`grep "家庭\|隔离\|Sandboxie\|沙箱" us-env/QUICKSTART.md` 计数 0（2026-12-21 00:05 档实测）。而 GUI 的 home_status/home_engage/home_disengage 分区、部署许可记录门禁、REAL_MACHINE_CHECKLIST_HOME.md 均已在库。老大打开 GUI 会看到新分区但快速上手文档完全不提，且真机验收执行者指引只有清单本体，缺一个用户可见性入口。

## 任务内容（单任务 40-50min，干完立即提交）

在 `us-env/QUICKSTART.md` 末尾追加一章 **「家庭版一键隔离（验收中，暂不可用）」**，覆盖以下六点：

1. **是什么**：一句话讲清外层事务（Sandboxie 来宾隔离 + 来宾出口五类校验 + 恢复点/一键恢复），与现有"一键美国"（v0.1 全局 TUN）是**独立分区、互不替代**。
2. **为什么标"未交付"**：DESIGN_V04 §11 第 4-5 步——真机矩阵尚未在 Windows 家庭版受控环境人工执行，通过前界面保持"未交付"标注，**不得当作可用功能使用**。
3. **前置条件**（只写核对动作，不写安装教程、不硬编版本号）：Sandboxie-Plus 需安装且版本/签名按官方下载页核对（引用 DESIGN_V04 §12 依据）；需在状态目录填写 `home_deployment_record.json` 部署许可记录（引用 diagnostics 的 read_home_deployment_record 门禁，未确认前 engage 不放行）。
4. **真机验收怎么做**：指路 `us-env/REAL_MACHINE_CHECKLIST_HOME.md`，说明由**老大本人**在受控环境按清单人工执行（12 项 + §0 边界 + §13 摘牌门禁），任何智能体不得代跑真实 apply/restore。
5. **出口校验语义**：简述五类校验（出口 IP 与宿主不同/DNS 走代理/DoH 阻断/53 直连阻断/代理停止无直连回落）失败关闭、UNKNOWN 不冒充已验证。
6. **常见问题**：engage 被拒的三类常见原因（部署记录缺失/无效、预检 UNSUPPORTED_EDITION、恢复点未清理需先恢复）。

## 验收标准（逐条可核）

1. 新章覆盖上述六点，与 `REAL_MACHINE_CHECKLIST_HOME.md` §0 边界口径**一致无冲突**（不得出现与清单矛盾的步骤或承诺）。
2. 全文不出现"已交付/已可用/立即可用"等表述；"未交付/验收中"标注语义与 GUI 分区一致（可 grep 断言）。
3. 引用的每个文件路径实测存在（显式路径逐一核对）；引用清单条目号与清单实际编号一致。
4. 不硬编版本号/引文/日期事实；Sandboxie 版本写"按官方下载页核对"。
5. 交付 `results/2026-12-21-doubao-home-quickstart-chapter.result.md` + `.review.md`（首行 VERDICT），LF SHA-256 申报（先实算后落笔），十组回归复跑不劣化（文档任务仍跑一遍确认零代码回归）。
6. Windows 原生复跑留白由 WorkBuddy 补齐（授权口径，自评扣 1 不计扣）。

## 边界（红线）

- 只许改：`us-env/QUICKSTART.md`、本任务文件、results/ 交付文件、results/INDEX.md + status.html（工具生成）。
- 不许改：GUI/apply.py/home_isolation.py/sandboxie_backend.py/diagnostics.py/清单/DESIGN/agent-hub/任何哈希锁定历史文件。
- **不得摘除任何"未交付"标注，不得把入口写成可用功能**——§11 第 5 步摘牌只能由老大真机验收通过后决定。
- 零真实网络/代理/DNS/Sandboxie/系统调用。
- 完整闭环：claim → 干活 → 任务头置 done → result + review（首行 VERDICT）→ 显式路径提交（[skip ci]）→ release 锁。
