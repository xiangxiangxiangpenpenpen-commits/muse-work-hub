**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：us-env DNS 异常契约统一

来源任务：`tasks/2026-12-18-doubao-dns-exception-contract.md`

- 完成度：10 / 10。完成 UnicodeError 家族到 DnsError 的转换、query_doh 契约说明、第 8 项自测、A4 新预期和全套回归。
- 正确性：10 / 10。超长标签在两个入口均以含“超长标签”的 DnsError 拒绝，query_doh 不再外溢 UnicodeError 且 opener 零调用；自测 8/8、边界 17/17、v0.1 为 8/0/0。
- 质量：9 / 10。采用最小异常转换，不移动网络事务、不改变传输/响应的 DohResult 结构；历史输出保留。扣 1 因为本轮仅 Linux 实测，Windows 的 8/8 与 17/17 仍需独立复跑。
- 合规性：10 / 10。未改 apply.py、DESIGN_V01、检查器、网关或他人历史结果；无网络、真实凭据或系统配置改动，提交将使用显式路径。

结论：自评 **PASS 39/40**。本返工完成异常契约要求，但不扩大解释为 Windows 真机或公网 DNS 防泄漏已验收。

## 独立评审

待独立评审。
