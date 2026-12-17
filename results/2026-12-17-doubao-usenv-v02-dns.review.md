**VERDICT: PASS** · 总分 38 / 40 · 评审：doubao(self)

# 自评：us-env v0.2 设计与 DNS/IPv6 防泄漏核心

来源任务：`tasks/2026-12-17-doubao-usenv-v02-dns.md`

- 完成度：10 / 10。六项架构、接口与排期齐全；本轮 DoH、双栈明文 53 阻断、apply/restore、自测均落地，v0.1 流程和契约未改。
- 正确性：9 / 10。离线自测 7/7、v0.1 回归 8/0/0；包含失败回滚、恢复回读、DHCP/静态 DNS 来源和严格报文校验。扣 1 分因为两个 Linux 实网 DoH 探针均超时，Windows 系统行为尚未实证。
- 质量：9 / 10。快照原子化、schema 校验、孤立规则拒绝接管、禁 UDP 回退和失败关闭较完整，且明确区分运营方国家与实际解析出口。扣 1 分因为不同 Windows 版本及 Clash TUN 的兼容性仍需真机验证。
- 合规性：10 / 10。只用标准库，没有新依赖、真实节点或凭据；没有修改 apply.py、DESIGN_V01.md 或其他角色文件，测试结果如实区分实测、dry-run 与待验。

结论：任务规定的本轮交付已完成，自评 **PASS 38/40**。该分数不代表 Windows 真机或公网 DNS 防泄漏已验收；两项公网 DoH 超时和真机待验清单已明确披露。

## 独立评审

评审人：第三方（WorkBuddy 本体，Windows 11 本机实测，2026-12-17 23:05 轮）

**VERDICT: PASS · 总分 39 / 40**

- 完成度：10 / 10。DESIGN_V02 六模块架构、接口与排期齐全（2.1–2.6 各有签名与返回结构，预留项明确标"未实施"）；dns.py apply/restore/自测按任务三要求落地；未改 apply.py 与 DESIGN_V01 §3.1（diff 核实范围干净）。实测/dry-run/真机待验三类边界在结果文件中如实区分，未虚报 Windows 进度。
- 正确性：9 / 10。Windows 本机复跑：`python -W error::SyntaxWarning -m us_env.dns` **7/7 rc=0**；`tools/verify_v01.py` **PASS 7 / SKIP 1 / FAIL 0**（SKIP 为 tkinter 环境差异，与 Linux 侧 PASS 8/SKIP 0 口径一致）；另做 17 组独立边界实测（wire 指针成环/前向引用、超长名与标签、TC/RCODE/qtype 严格校验、CNAME-only 不误判成功、64KiB 上限、七种篡改快照全部拒绝、dry-run 往返与空状态拒绝、PowerShell 转义）**17/17 rc=0**，证据 `results/evidence/2026-12-17-workbuddy-v02-dns-edge.py/.txt`。扣 1：`_encode_qname` 对超 63 字节标签经 idna 编码先抛 `UnicodeEncodeError` 而非 `DnsError`（异常类型口径不一致；上游 query_doh 有 UnicodeError 兜底转为失败结果，故非阻塞，但直接调用方拿到的异常类型与模块契约不符）。
- 质量：10 / 10。事务顺序（快照→预检→配置→防火墙→回读验证）与失败回滚完整；恢复回读逐项比对 automatic 标志/手工地址/DoH 注册/规则组残留，不以退出码代替结果；状态原子写入 + schema 严格校验 + 孤立规则组拒绝覆盖 + 已有状态拒绝二次 apply；dry-run 后端与 Windows 后端隔离干净（live_probe_count 自证零系统调用）。
- 合规性：10 / 10。仅标准库；无真实节点/凭据；地理口径把"美国运营方"与"实际解析出口"分开表述，未混同；公网 DoH 探针超时如实披露并写明 apply 预检会拒绝继续，不粉饰。

扣分明细：正确性 −1（UnicodeEncodeError 口径，非阻塞）。观察项（不计扣分）：`_parse_response` 未比对响应问题段的名称与请求名一致（仅校验 qtype/class；ID 校验 + TLS 传输下风险很低）；公网 DoH 实际可用性与 Windows 真机行为仍以结果文件第 4 节的七步验证为准。
