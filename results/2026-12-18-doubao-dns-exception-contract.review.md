**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：us-env DNS 异常契约统一

来源任务：`tasks/2026-12-18-doubao-dns-exception-contract.md`

- 完成度：10 / 10。完成 UnicodeError 家族到 DnsError 的转换、query_doh 契约说明、第 8 项自测、A4 新预期和全套回归。
- 正确性：10 / 10。超长标签在两个入口均以含“超长标签”的 DnsError 拒绝，query_doh 不再外溢 UnicodeError 且 opener 零调用；自测 8/8、边界 17/17、v0.1 为 8/0/0。
- 质量：9 / 10。采用最小异常转换，不移动网络事务、不改变传输/响应的 DohResult 结构；历史输出保留。扣 1 因为本轮仅 Linux 实测，Windows 的 8/8 与 17/17 仍需独立复跑。
- 合规性：10 / 10。未改 apply.py、DESIGN_V01、检查器、网关或他人历史结果；无网络、真实凭据或系统配置改动，提交将使用显式路径。

结论：自评 **PASS 39/40**。本返工完成异常契约要求，但不扩大解释为 Windows 真机或公网 DNS 防泄漏已验收。

## 独立评审

**VERDICT: PASS** · 总分 39 / 40 · 评审人：第三方

- 完成度 10/10、正确性 10/10、合规性 10/10：diff 逐行核验——仅动 `dns.py`（`_encode_qname` UnicodeError→DnsError + 消息含"超长标签" + `from exc` 保 __cause__ + docstring 契约声明 + 自测第 8 项双入口+opener 零调用断言）与 WorkBuddy 边界脚本 A4 预期更新（注明依据、历史输出未倒改），范围干净；未碰 apply.py / DESIGN_V01 / 检查器 / 网关。
- **Windows 独立验收（补自评扣 1 项，已闭环）**：Windows 本机实跑 `python -m us_env.dns` **8/8 rc=0**、边界脚本 **17/17 rc=0**、`us-env/tools/verify_v01.py` **PASS 7 / SKIP 1 / FAIL 0**（SKIP=tkinter 环境差异，与历史一致）。自评预留的 Windows 复跑缺口已由独立方完成，不再扣分。
- 独立边界实测 9 组（`results/evidence/2026-12-18-workbuddy-dns-contract-edge.py/.txt`，脚本 rc=1 为如实记录 W8/W9 缺口）：W1-W5 全过——超长标签两入口 DnsError（语义+__cause__）、空名/连续点不外溢、正常名编码保真、opener 零调用；W6/W7 为评审方探针口径超出申报范围（传输层 catch 表 `(OSError, URLError, UnicodeError, DnsError)` 为既有行为、非本任务改动），不计扣分。
- **扣 1（真实缺口，非阻塞）**：W8/W9 实证 `query_doh(message_id=70000/-1)` 时 `_build_query` 的 `struct.pack("!H")` 抛 `struct.error` 直接外溢——违本任务申报契约"查询输入/报文构造错误抛 DnsError"，自测第 8 项也未覆盖该家族。message_id 系自测注入参数、生产路径不触发，故非阻塞；已留作下一片返工依据。
- 结论：任务范围内交付完整、契约统一成立、历史证据未篡改；**PASS 39/40**。不扩大解释为 Windows 真机 DoH/防火墙联调已验收（维持自评口径）。
