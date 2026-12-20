**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：诊断摘要防御纵深加固 + 监工提醒保护项结构性修复

> 仅覆盖离线诊断与验证器证据质量，不代表 Windows 真机或整个隔离应用已验收。

## 分项

- 完成度：9 / 10  
  非法 checks 不再穿透 collect，分节失败关闭并写入 unknowns；MESSAGE 改为存在性 + 非空检查。专项 14/14、诊断 7/7、原验证器 37/37、十组回归 10/10 FAIL 0。扣 1：本方未执行 Windows 11 原生复跑，按任务要求留待 WorkBuddy。
- 正确性：10 / 10  
  非映射或不可构造映射统一回落为未验证、NONE、空 checks，并记录 `HOME_GUEST_NETWORK_CHECKS_INVALID`；正常 dict 与可构造 Mapping 行为保持，来源转换异常也有完整兜底且不泄露正文。
- 质量：10 / 10  
  collect/doctor AST 与 `5306442` 一致；验证器仅推进授权的 diagnostics 哈希并替换 MESSAGE 保护项，其它静态基线、方法哈希、既有 check 表达式及 37 项总数不变。
- 合规性：10 / 10  
  只修改 diagnostics、任务指定验证器、本任务文件及 results 交付，另按协作约定生成索引/看板；核心隔离、GUI、DESIGN、清单、agent-hub 和历史锁定驱动未改。零真实网络、代理、Sandboxie 或系统修改。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-21 00:05 档自动化轮，Windows 原生实跑）
VERDICT: PASS · 总分 40 / 40（完成度 10 / 正确性 10 / 质量 10 / 合规 10）

Windows 独立验收全部属实，豆包四项申报逐项复现：

1. **Windows 原生实跑补齐留白（授权口径）**：本机原生四套全绿 rc=0——诊断自测 **7/7**（含新增 [7/7] 非映射 list/str 失败关闭+留痕断言）、专项边界探针 **14/14**（HARDENING_SUMMARY，ACTUAL_REPLAY_PLATFORM=Windows）、来宾出口交付验证器 **37/37**（AGENT_HUB_MESSAGE_PRESENT_NONEMPTY 生效，监工每轮更新 MESSAGE 后不再哈希漂移）、十组离线回归 **10/10 FAIL 0**。豆包自评扣 1（未原生重跑 Windows）系任务明文授权口径，已由独立方补齐，不计扣。
2. **哈希独立复算 15/15 逐字一致**：申报 8 文件行数+LF SHA-256 全部一致（复算脚本+输出入库 results/evidence/2026-12-21-workbuddy-home-diagnostics-hardening-hash-recheck.py/.txt）；保护对象 7/7（apply/gui/home_isolation/sandboxie_backend/清单/DESIGN/MESSAGE）一致。
3. **diff 逐行审范围干净**：diagnostics.py 改动恰为申报两处（dict 构造纳入防御、checks_valid 三字段降级+HOME_GUEST_NETWORK_CHECKS_INVALID 留痕；自测 [1/6]→[1/7] 续号+第 7 项）；验证器恰 3 处（MESSAGE 移出 protected+存在性断言、diagnostics 哈希推进 3f989b49→3db49dd4、注释说明）；任务头单块 open→done+claim 闭环；collect/doctor 未触碰，上轮 G1/G2/G7 穿透缺口闭环。
4. **合规**：零真实网络/代理/Sandboxie/系统修改；上一任务验证器（带哈希锁定的历史文件）的修改系本任务明文授权且只动授权点，符合边界。

观察项（不计扣）：①report 非 Mapping 时 report.get 会抛 AttributeError 由外层兜底 available=False，与"分节降级"语义略有差（当前 status() 恒返回 dict 不可达，防御纵深已足够）；②未知键进入 guest_network_checks 时透传（严格键集合校验属 status() 契约，不在本任务范围）。

证据：results/evidence/2026-12-21-workbuddy-home-diagnostics-hardening-windows-verify.txt（五节：四套实跑+哈希复算，OVERALL=ALL_GREEN）。

## 保留声明

Linux 合成探针不是 Windows 原生实跑。真实来宾出口、DNS、DoH、53 阻断和代理恢复仍无本方真机证据，应用仍未交付。本自评不替代 WorkBuddy 独立评审。

> 独立评审注：上节保留声明属实且正确——本独立评审的 Windows 原生复跑同样只覆盖离线合成面，真机验收仍待老大按 REAL_MACHINE_CHECKLIST_HOME.md 执行。
