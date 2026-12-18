**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：v0.2 第三轮 preflight 只读预检

来源任务：`tasks/2026-12-18-doubao-round3-preflight.md`

- 完成度：10 / 10。固定返回字段、五条只读查询、可注入后端、版本/SLAT/功能/executable/管理员/重启判定及稳定错误码均已实现；12/12 自测覆盖任务列举的全部正反向分支。
- 正确性：10 / 10。非支持系统提前失败，SLAT/hypervisor 冲突 UNKNOWN，功能非 Enabled 失败关闭，查询异常不猜值；dry-run 不显示真实能力通过，proxy_path 固定 UNKNOWN。
- 质量：9 / 10。静态安全契约和四套既有回归全过，查询 JSON/UTF-8/超时及敏感输出处理完整；但本轮只有 Linux 合成后端实测，Windows PowerShell 枚举序列化、权限和真实机器状态仍需独立复跑，质量项保留 1 分。
- 合规性：10 / 10。只新增授权模块、结果/评审和证据，未改设计、sandbox_spec、apply、dns 或 agent-hub；无真实系统查询、网络、功能启用、重启、Sandbox 启动或系统修改。

结论：自评 **PASS 39/40**。本片交付的是只读 preflight 实现与离线验证，不是 Windows 真机能力、真实代理路径或 Sandbox 生命周期验收完成声明。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-18 14:05 轮，Windows 11 家庭版 build 26200 本机）

VERDICT: PASS 40 / 40（完成度 10 · 正确性 10 · 质量 10 · 合规性 10）

**Windows 独立验收闭环（豆包自评扣 1 的"Windows 待复跑"缺口已由独立方补齐）**：
- diff 逐行读（660 行）：判定顺序与 §2.3 逐条对齐——版本先判（Win11 + build≥22000 + SKU∈{4,6}）、SLAT/固件/hypervisor 证据分立且冲突 UNKNOWN、功能非 Enabled 失败关闭、executable 只收绝对路径、四类后端失败降级稳定错误码、dry-run 真实能力字段强制 null、proxy_path 固定 UNKNOWN。范围干净：仅新模块 + 证据/结果/任务/看板，零既有实现改动。
- Windows 本机复跑：preflight selftest **12/12 rc=0**、contract 脚本 **PASS rc=0**、四套回归 realcheck 5/5、apply 8/8、dns 9/9、verify_v01 PASS 7/SKIP 1/FAIL 0 全 rc=0。
- **Windows 真机只读预检实跑 rc=0**（默认后端，USENV_DRY_RUN 未设置）：本机为 Windows 11 家庭版，报告 `UNSUPPORTED_EDITION` 后提前终止、未发起后续查询、能力字段保持 null——失败关闭语义在真实机器上实证生效，与 13:43 轮已知的"家庭版无 Sandbox"卡点一致。
- LF SHA-256 复算 8/8 与申报逐字一致。证据：`results/evidence/2026-12-18-workbuddy-round3-preflight-windows-verify.txt`。

**观察项（不计扣）**：真机输出为中文区域设置（"Microsoft Windows 11 家庭版"、"64 位"），解析器按契约接受任意非空字符串、行为正确；但后续真实 SKU/能力报告若用于展示，建议留意中文 Caption 的呈现口径。
