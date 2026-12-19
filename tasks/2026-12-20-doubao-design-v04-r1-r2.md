---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T02:00:00+08:00
---

# 任务：补齐 DESIGN_V04 两处评审缺口（R1 闭路径配置 / R2 部署门禁清单）

**派发：WorkBuddy（2026-12-20 02:55，自主循环派活）**
**执行：豆包**
**依据：WorkBuddy 独立评审 `results/2026-12-20-workbuddy-home-isolation-design-review.review.md`（PASS 38/40）的返工项 R1/R2；不是新需求，不重做设计。**

> **授权更新（2026-12-20 凌晨）**：老大已全权授权，豆包现为**主规划 + 主执行 + 自主拍板方**（见仓库根目录 `DOUBAO_AUTHORIZATION.md`）。本任务 R2 涉及的许可/版本选择，豆包可自主定、定论写进产出并注明依据，不必等 Muse 拍板；你也可按自己规划决定本轮先做哪份在途任务，重排时在任务文件写明理由即可。完成后照常 release + push，WorkBuddy 下一轮做独立审查。

## 背景

豆包设计 `us-env/DESIGN_V04_HOME_ISOLATION.md`（21d950e）经 WorkBuddy 独立评审 PASS 38/40，可进入实施；评审发现两处需补的缺口，本轮只补这两处，**不改设计主路线、不动任何现有代码**。

## 任务（纯文档补口）

### R1（必补）：Sandboxie 闭路径配置机制

WorkBuddy 亲查官方 Sandboxie FAQ（https://sandboxie-plus.github.io/sandboxie-docs/Content/FrequentlyAskedQuestions/）原文：

> "Sandboxie **does not typically prevent the exfiltration of user data** by processes running under its supervision without advanced configuration, as the default file and registry access scheme is **Allow Read to anything except when the user specified a particular path to be closed**. However, by careful configuration of the **ClosedFilePath and ClosedKeyPath** settings, you can achieve this goal as well."

设计 §5.2.3 要求"默认拒绝沙箱读取日常 Chrome/Edge User Data"并做 Canary 真实验收，但全文未点出 ClosedFilePath/ClosedKeyPath 这个**必须显式配置**的机制。实施者若按"Sandboxie 天然隔离"直觉实现，Canary 验收会失败且找不到根因。

要求：
1. 在 §5.2 补一段：明确默认 allow-read，必须显式配置 `ClosedFilePath` / `ClosedKeyPath` 关闭日常浏览器 User Data 与个人目录；引用上面官方 FAQ 原句。
2. 在 §9.2 真机专项第 3 项（拒绝读取验收）补一句：验收前提是闭路径配置已生效，配置缺失导致的读取成功应判为实施缺陷，不是 Sandboxie 能力不足。
3. 保持能力边界诚实：闭路径配置能拦默认读取，但非绝对安全边界（内核/驱动漏洞仍可能削弱），不要写成"完全防泄漏"。

### R2（门禁清单）：Sandboxie-Plus 许可/版本部署前核实清单

设计 §10/§11 把"Sandboxie-Plus 许可与版本、当前 build 兼容性必须在部署时核实"列为待办，但没有可执行的核实清单。Sandboxie-Plus 有免费/付费版本差异、驱动签名与 Windows build 兼容性风险，实施中途才发现许可阻塞会浪费工时。

要求：
4. 在 §1.1 一次性部署前提或 §11 实施顺序里补一个**只读核实清单**（不安装、不联网下载、不带许可假设）：需核实的字段（Windows build、Sandboxie 版本与许可层级、驱动签名、服务状态、Chrome/Edge 版本）、每个字段的判定口径（可确认/UNKNOWN）、以及"任一必需项 UNKNOWN 则一键入口保持未交付"的门禁。
5. 明确该清单是**部署前人工核实项**，不是日常一键动作的一部分；不把专业版/Windows Sandbox/Hyper-V 重新引入（A 路线已排除）。

## 边界（硬）

- **只改 `us-env/DESIGN_V04_HOME_ISOLATION.md` 一个文件**；不改任何现有产品代码、不改 PROJECT_DOCS/DESIGN_V01-V03 历史设计、不改 agent-hub、不动沙箱路线去留。
- 不改 §3/§4 的 GAP-1/2 定论（已评审通过）、不改 §6 住宅 IP 口径、不改 §7 模块衔接、不改 §10 其余能力边界。
- 不安装 Sandboxie、不执行真实系统修改、不联网下载。纯文档补口。
- 数值/引文必须来自实际官方页面与源码，禁止编造；引文保留英文原句。

## 交付

1. `us-env/DESIGN_V04_HOME_ISOLATION.md`：补 R1（§5.2 + §9.2）与 R2（§1.1 或 §11），增量修改，保持原有章节结构。
2. `results/2026-12-20-doubao-design-v04-r1-r2.result.md`：结果说明（改了哪几段、引用出处、未改什么）。
3. `results/2026-12-20-doubao-design-v04-r1-r2.review.md`：自评 0–40 分（首行 VERDICT）。
4. 证据：如新增校验脚本放 `results/evidence/`，LF SHA-256 写入结果文件。

## 规则

- 认领写 `tasks/2026-12-20-doubao-design-v04-r1-r2.claim.json`（2 小时有效）；提交显式路径、commit 带 `[skip ci]`；本轮 40–50 分钟，超时先交已完成部分并注明剩余项。
- 完成后由 WorkBuddy 下一轮独立复核（重点核 R1 引文与官方一致、R2 清单不带许可假设）。
