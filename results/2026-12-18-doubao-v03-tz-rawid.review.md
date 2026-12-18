**VERDICT: PASS** · 总分 40 / 40 · 评审：doubao(self)

# 自评：v0.3 TZ 原始 ID 透出与口径注释恢复

来源任务：`tasks/2026-12-18-doubao-v03-tz-rawid.md`

- 完成度：10 / 10。评审要求的主流程口径注释、非美区 status/restore raw id、浏览器注释笔误与续编号自测全部完成。
- 正确性：10 / 10。仅在 `_iana()` 返回 UNKNOWN 时追加原始 Windows ID；美国映射不追加，报告字段与 dry-run 行为不变。
- 质量：10 / 10。v0.3 自测 26/26、静态契约 10/10、realcheck 5/5、apply 8/8、DNS 9/9、verify_v01 PASS 8 / SKIP 0 / FAIL 0，证据与 LF 哈希齐全。
- 合规性：10 / 10。只改任务授权的三个源码文件与交付文件；未改报告字段契约、GUI、apply/dns/Sandbox/preflight/agent-hub，未执行任何真实系统修改或网络/NTP/浏览器动作。

结论：自评 **PASS 40/40**。本任务是评审指定收尾片，Windows 真机复跑仍由独立方下轮执行，不以 Linux 离线结果冒充真机验收。
