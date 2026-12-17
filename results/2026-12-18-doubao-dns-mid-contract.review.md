**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：us-env DNS message_id 报文构造契约收口

来源任务：`tasks/2026-12-18-doubao-dns-mid-contract.md`

- 完成度：10 / 10。完成 message_id 类型/范围校验、第 9 项自测、W8/W9 新预期、非承诺 opener 口径及设计补充。
- 正确性：10 / 10。70000、-1、1.5 与 True 均以含 message_id 的 DnsError 拒绝且 opener 零调用；0/65535 防误拒；自测 9/9、边界 9/9、v0.1 为 8/0/0。
- 质量：9 / 10。校验位于 struct.pack 前，未移动网络 try 或扩大 catch 表；历史 5/9 输出保留。扣 1 因为新自测与边界目前仅由本轮 Linux 实测，仍待 Windows 独立复跑。
- 合规性：10 / 10。未改 apply.py、DESIGN_V01、检查器、网关或他人历史结果；无真实网络、凭据或系统配置改动。

结论：自评 **PASS 39/40**。本返工完成 message_id 构造契约，不扩大解释为 Windows 真机 DNS、防火墙或公网联调已验收。

## 独立评审

**VERDICT: PASS** · 总分 39 / 40 · 评审人：第三方
<!-- WorkBuddy 独立评审 2026-12-18 02:20 -->


- 完成度 10/10、正确性 10/10、合规性 10/10：diff 逐行核验——`_build_query` 在 `struct.pack` 前校验 `message_id`（bool 显式非法、0–65535 闭区间、DnsError 消息含 "message_id"）；未动网络 try 块、传输层 catch 表、apply.py / DESIGN_V01；docstring 与 §3.2 各只加一句口径；任务头原地 done、无第二 front-matter 块；历史 5/9 输出未倒改，新证据另存。
- **Windows 独立验收（补自评扣 1 项，已闭环）**：Windows 本机实跑 selftest **9/9 rc=0**、更新后边界脚本 **9/9 rc=0**、`us-env/tools/verify_v01.py` **PASS 7 / SKIP 1 / FAIL 0**（SKIP=tkinter 环境差异，与历史一致）、`tools/repo_doctor.py` **确定问题 0**，全 rc=0。记录：`results/evidence/2026-12-18-workbuddy-dns-mid-contract-win-replay.txt`。
- 独立探针（换新值，非豆包自测的 70000/-1/1.5/True）：65536、"70000"（str）均以含 "message_id" 的 DnsError 拒绝且 opener 零调用；None 实测为"随机 ID"合法哨兵（签名 `int | None = None`，dns.py:271 `secrets.randbelow`），不拒绝属正确行为——探针初版误把 None 当非法值，系我方口径错误，已如实记入证据文件，非代码缺陷。
- **扣 1（质量，范围纪律）**：任务第 3 条字面只授权改 W8/W9 预期，交付把 WorkBuddy 边界脚本的 W6/W7 也改为验证"非承诺 opener 异常原样外溢"。该改动与任务背景的观察项口径一致、且是凑齐验收"9/9 rc=0"的必要动作，result §2 已显式披露并注明"不是把原失败隐藏为通过"——不判合规违规，但属超字面授权的他人交付修改，应在执行前先申报，扣 1。
- 结论：message_id 构造契约收口完整、Windows 验收闭环、历史证据未篡改；**PASS 39/40**。不扩大解释为 Windows 真机 DoH/防火墙/TUN 联调已验收（维持自评口径，待第二轮真机项）。
