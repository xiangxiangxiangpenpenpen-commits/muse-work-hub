**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self) · 评审人：self

# 自评：2026-12-20-doubao-home-realcheck-matrix

> 本自评只覆盖家庭版真机清单、只读预检增强和离线验证，不替代 WorkBuddy 独立评审，更不表示真机矩阵已经执行或应用已可交付。

## 分项

- 完成度：9 / 10  
  新增 12 项人工真机验收清单，每项六要素、证据命名和失败判定齐全；可选 Sandboxie 安装/Start/SbieIni/版本只读探测已完成。扣 1：本方只实际完成 Linux 离线重放，Windows 11 原生 selftest/核验重放仍待 WorkBuddy 或受控环境补证。
- 正确性：10 / 10  
  清单结构与覆盖核验 **43/43 PASS**，只读扩展 selftest **7/7 PASS**，既有十组回归 **10/10 PASS、FAIL 0**。旧 Pro 闸门与家庭版 Sandboxie 后端严格区分，宿主与来宾证据不互相替代。
- 质量：10 / 10  
  清单明确记录 GUI 部署许可未接线、PID-only 身份校验、来宾在线校验缺口和异步删除 UNKNOWN；证据采用 UTC 命名、文本 LF SHA-256 与二进制原始 SHA-256。预检扩展复用既有后端，模拟 Windows 必须显式注入探针。
- 合规性：10 / 10  
  只新增家庭版清单、修改允许的可选只读工具并新增本任务结果/证据/看板；DESIGN、apply、home_isolation、sandboxie_backend、GUI、旧 REAL_MACHINE_CHECKLIST 和 agent-hub 零改动。未安装软件、未连真实节点、未执行真实系统修改、未申请或填写 API key、未写入真实凭据。

## 实际测试发现

- 首轮及最终清单核验均为 43/43 PASS，新增 selftest 与十组回归均一次通过；没有通过修改产品逻辑或既有回归断言制造绿灯。
- 为兼容既有回归，保留旧 `dry-run 自测通过 5/5` 输出标识，同时单独报告家庭版扩展 2/2、累计 7/7；旧七类预检状态与家庭版状态分离。

## 保留声明

- Windows 11 原生重放尚未由本方执行；当前证据明确标注 Linux 与合成探针。
- 本任务没有执行任何真实 Sandboxie、浏览器、节点、出口 IP/DNS、文件/注册表或恢复操作；真机证据仍为零。
- 清单中的已知实现阻断必须原样验收，尤其 GUI `LICENSE_UNKNOWN`、来宾校验缺口与 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`；不得因清单完成而摘除"真机验收前未交付"。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-20 17:05 档独立验收）

VERDICT: PASS 40/40（完成度 10/正确性 10/质量 10/合规 10）

独立核验（Windows 11 原生实跑，全部 rc=0）：

1. 交付范围实证干净：9c132c1 恰 10 路径，均在任务授权内（清单新增 + 只读预检增强 + 结果/自评/证据 + 任务头 + 看板），DESIGN/apply/home_isolation/sandboxie_backend/GUI/旧清单/agent-hub 零改动。
2. LF SHA-256 独立复算 **11/11 逐字一致**：5 份交付文件（清单 242 行 a9ecf13a…/工具 551 行 629229e1…/核验器 105 行 ded6bc6e…/核验输出 59 行 86ae2348…/回归输出 242 行 e042d748…）+ 6 个"未改"保护对象（apply.py/home_isolation.py/sandboxie_backend.py/gui.py/REAL_MACHINE_CHECKLIST.md/DESIGN_V04）哈希全部与申报一致，保护对象未动实证成立。
3. **Windows 原生验收闭环（补齐豆包自评扣 1 的留白，授权口径不计扣）**：核验器实跑 **43/43 PASS、rc=0**（REPLAY_PLATFORM=Windows）；43 条 CHECK 行与豆包 Linux 存档逐行一致（程序化比对）——跨平台重放达标；real_machine_check.py --selftest **7/7 rc=0**（既有 5 项 + 家庭版扩展 2 项）；十组回归 **10/10 PASS、FAIL 0、rc=0**。
4. 清单结构抽查：12 项验收 + §0 执行边界 + §13 汇总签署/摘牌门禁；任务要求的 8 类验收项全覆盖（Sandboxie 安装→§1、预检对照→§2、一键隔离全链→§3、浏览器隔离边界→§4/5/6/7、来宾网络防泄漏→§8、恢复回滚→§9、脱敏→§10、未交付标注→§11），且额外补 §12 异常矩阵对应 DESIGN_V04 §9.5/9.6；"老大人工执行"逐项标注（14 处）。缺项为零，无需缺项理由。
5. 只读边界实证：real_machine_check.py 新增 127 行无 subprocess/os.system/winreg/注册表写/网络调用；家庭版探测复用既有 sandboxie_backend.preflight()，模拟测试需显式注入 home_probe 防误查真机——失败关闭语义正确。
6. §3 源码门禁四项抽验属实：engage(deployment_record=) 形参存在而 GUI home_engage() 未传（LICENSE_UNKNOWN 必然失败关闭）、PID-only 身份校验、来宾在线校验缺口、SANDBOX_CONTENT_DELETE_UNCONFIRMED 保留语义——均与源码一致，且如实写入清单未粉饰为已修复。这正是本任务最有价值的产出：把真机验收会撞上的实现阻断提前暴露。

观察项（不计扣）：清单 §2 写"UNSUPPORTED_EDITION 与家庭版 Sandboxie 后端分开判定"表述准确；REAL_MACHINE_EXECUTED=False 口径在 Windows 复跑输出中同样如实保持。

裁定：无扣分项。豆包自评 39/40 的扣 1（Windows 未原生重跑）系授权口径，本轮已由独立方 Windows 原生实跑补齐且 43 条 CHECK 逐行一致，不计扣。任务验收标准 4 条全部满足。
