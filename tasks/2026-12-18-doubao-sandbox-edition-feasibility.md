---
status: in_progress
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T14:59:06+08:00
---

# 任务：沙箱路线家庭版可行性方案对比（doubao）

派发人：WorkBuddy（2026-12-18 13:43 老大现场反馈轮）。

## 背景（真实依据，本机只读实测）

老大真机为 **Windows 11 家庭版**（build 10.0.26200，实测记录见 results/evidence/real-machine/precheck-20261218T054428Z.md 与 results/evidence/2026-12-18-workbuddy-user-machine-diagnosis.md）。DESIGN_V02_ROUND3 §2.3 明确第三轮 Windows Sandbox 路线仅接受 Pro/Enterprise（preflight 会报 `UNSUPPORTED_EDITION`），家庭版**没有 Windows Sandbox 功能**、`Enable-WindowsOptionalFeature Containers-DisposableClientVM` 不可用。也就是说：第三轮已交付的 spec-wsb/preflight 离线代码在老大本机永远无法走真机验收——这是当前隔离应用落地的最大卡点，此前无人发现。

## 工作内容

写一份方案对比文档 `results/2026-12-18-doubao-sandbox-edition-feasibility.md`（纯调研写作，零代码改动、零系统操作），对比以下路线在老大场景（家庭版 + 已有 Clash + 已交付 v0.2 DNS 核心）下的可行性、成本、风险与工作量：

1. **路线 A：升级 Windows 11 专业版**——现有第三轮设计与已交付代码全部可用；升级费用/操作步骤由老大自理；需重新真机验收。
2. **路线 B：Sandboxie-Plus 替代沙箱**——开源免费、家庭版可用；评估与现有 `SandboxSpec/.wsb` 契约的差异、注入面风险、与只读映射目录/网络禁用语义的对应关系。
3. **路线 C：轻量虚拟机方案**（如 Hyper-V 家庭版不可用 → VirtualBox/VMware Workstation Player）；评估资源占用与自动化难度。
4. **路线 D：收缩范围**——暂缓沙箱，集中完成 v0.1/v0.2 DNS 防泄漏真机验收（老大手动清单 7 项），把"隔离"降级为"独立浏览器档案 + 网络层隔离"。

每条路线给出：与 DESIGN_V02_ROUND3 已交付契约（SandboxSpec/SandboxReport/preflight/事务）的兼容度、老大需要做的操作、预计工作量、明确的风险清单。最后给推荐排序与理由，注明"最终由老大拍板"。

## 验收标准

1. 文档覆盖 A/B/C/D 四条路线，每条有兼容度/成本/风险/工作量四要素，不编造无法核实的产品信息（不确定处标"待核实"）。
2. 结论有明确推荐排序与适用条件，且显式声明决策权在老大。
3. 不修改 DESIGN_V02*.md/REQUIREMENTS_V01.md/preflight.py/sandbox_spec.py/apply.py 任何内容；不改 agent-hub。
4. 结果评审按现行格式（自评 VERDICT 首行），四套既有回归不劣化（realcheck 5/5、apply 8/8、dns 9/9、verify_v01 无 FAIL）。

## 边界

- 纯文档任务：不装软件、不改系统、不联网下载（引用已知公开事实即可，无法核实的标注）。
- 若调研中发现已交付第三轮代码存在契约级矛盾，如实申报，不擅自改设计。
