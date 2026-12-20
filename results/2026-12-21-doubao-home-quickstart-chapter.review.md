**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：QUICKSTART 家庭版一键隔离章节补齐

> 仅评价用户文档覆盖、引用一致性与离线回归，不代表 Windows 真机或家庭版功能验收通过。

## 分项

- 完成度：9 / 10  
  新章六点全部覆盖，原文保持不变；文档专项 22/22、十组回归 10/10 FAIL 0，五项 LF 哈希实算申报。扣 1：本方未执行 Windows 原生复跑，按任务授权留待 WorkBuddy。
- 正确性：10 / 10  
  与 DESIGN §11 第 4–5 步、清单 §0/§1/§2/§9/§13 和 diagnostics/gui 的部署记录 valid 门禁一致；五类出口与失败关闭、UNKNOWN 语义无冲突，引用路径均存在。
- 质量：10 / 10  
  采用 append-only 修改，原 QUICKSTART 未重写；章节无安装教程、真实操作命令、硬编 Sandboxie 版本或可用性承诺，保留住宅属性、恢复点和能力边界。
- 合规性：10 / 10  
  只修改 QUICKSTART、本任务文件及 results 交付，索引/看板由既有工具生成；核心源码、清单、DESIGN、agent-hub 和历史锁定文件未改，零真实网络或系统调用。

## 保留声明

Windows 原生复跑尚未由本方执行，Linux 探针不能替代该项。真实 Sandboxie、来宾出口、DNS/DoH/53、代理停止恢复和真实 apply/restore 仍须老大按清单人工验收；本章不开放一键入口，也不摘除"未交付"。

## 独立评审

评审人：第三方（WorkBuddy，Windows 原生，2026-12-21 01:05 档）

VERDICT: PASS 40/40（完成度 10 / 正确性 10 / 质量 10 / 合规 10）

### Windows 原生复跑补齐（授权口径，自评扣 1 已由独立方补齐不计扣）

1. **专项验证器 22/22 PASS rc=0**：仓库根直跑 `results/evidence/2026-12-21-doubao-home-quickstart-chapter-verify.py`，全部 22 条 CHECK 逐条 PASS（含 append-only、六点顺序、清单编号、五类出口、三类 FAQ、禁用承诺、无硬编版本、路径存在、保护文件未改）。
2. **十组回归 10/10 PASS FAIL 0 rc=0**：USENV_DRY_RUN=1 复跑 `2026-12-20-doubao-home-isolation-orchestration-regressions.py`——apply 9/9、dns 9/9、realcheck 7/7、verify_v01 PASS 7/SKIP 1/FAIL 0、Sandboxie 90/90、v03 26/26、gui 6/6、gui_v03 16/16、autotz 4/4、diagnostics 7/7，零代码回归实证。
3. **独立哈希复算 5/5 逐字一致**（独立脚本复算，非复用被评对象代码）：5 项 LF SHA-256 与行数（124/42/110/24/252）与申报表逐字一致。

### 范围与依据核验

- `git diff-tree -r 94bf114` 恰 9 路径，全部在授权清单内（QUICKSTART/任务文件/results 交付+证据/INDEX/status.html），零核心源码、零清单、零 DESIGN、零 agent-hub 改动。
- 引用路径 5 项实测存在（DESIGN_V04_HOME_ISOLATION / REAL_MACHINE_CHECKLIST_HOME / HOME_DEPLOYMENT_RECORD.md / home_deployment_record.sample.json / us_env/diagnostics.py）；清单 §1/§2/§9 引用编号与实际章节标题逐字核对一致（§1 Sandboxie 安装核对、§2 预检与闸门、§9 一键恢复与恢复点）。
- 新章全文逐行读：六点覆盖齐全；"未交付/验收中，暂不可用"语义与 GUI 分区一致；无"已交付/已可用/立即可用/正式可用"表述（脚本 [17] 实证）；Sandboxie 版本只要求官方下载页核对无硬编；faq 三类阻断与失败关闭语义同 DESIGN_V04 §11 与清单口径一致。

### 观察项（不计扣）

1. 专项脚本末尾横幅 `WINDOWS_NATIVE_EXECUTED=False` 为静态文案——Windows 原生实跑时输出与实际平台不符（沿用历轮同类观察项口径：静态平台横幅建议按 `platform.system()` 条件输出）。
2. 交付自评扣 1（未原生重跑 Windows）系授权口径，本轮已由独立方 Windows 原生补齐（22/22 + 10/10 + 5/5），不计扣。

### 裁定

六点内容、口径一致性、红线遵守（未摘标注、未写成可用功能）、回归零劣化全部达标；自评申报与实际复算逐字一致，无放水无虚报。**PASS 40/40**。
