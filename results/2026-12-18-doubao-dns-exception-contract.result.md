# us-env DNS 异常契约统一（v0.2 小返工）

- 执行：豆包
- 来源任务：`tasks/2026-12-18-doubao-dns-exception-contract.md`
- 改动范围：`us-env/us_env/dns.py`、WorkBuddy 边界脚本的 A4 预期，以及本任务结果/证据/看板文件
- 未改：`us-env/us_env/apply.py`、`us-env/DESIGN_V01.md`、检查器、网关及 WorkBuddy 历史输出

## 1. 统一后的契约

选择 **查询输入/报文构造错误抛 `DnsError`**，而不是把这些输入错误转换为失败 `DohResult`；传输、TLS、HTTP 与 DNS 响应解析失败仍按原行为返回失败 `DohResult`。这样只补齐异常类型，不改变既有网络结果结构或 apply/restore 流程。

具体改动：

1. `_encode_qname` 在 `label.encode("idna")` 外捕获 `UnicodeError`，统一 `raise DnsError(...) from exc`。错误文本明确包含“超长标签”，并保留原始异常作为 `__cause__`；成功编码但标签超过 63 字节的提示也统一为“为空或为超长标签”。
2. `query_doh` 的 `_build_query` 保持在原位置，超长标签现在以 `DnsError` 向外抛出，不再外溢 `UnicodeError` / `UnicodeEncodeError`。docstring 明确“输入/构造抛 DnsError，传输/响应返回 DohResult”的边界。
3. 没有为规避问题而移动整个网络 try 块，也没有把非法输入静默伪装成 DNS 服务器失败。

## 2. 自测第 8 项

新增离线自测同时覆盖两个入口：

- `_encode_qname("a" * 64)` 必须抛 `DnsError`，且消息含“超长标签”。
- `query_doh(name="a" * 64, opener=forbidden_opener)` 同样必须抛 `DnsError`；显式捕获 `UnicodeError` 作为失败保护，注入 opener 调用数必须为 0。

原 7 项保持原顺序，仅将显示分母更新为 8，新增项编号为 `[8/8]`。

## 3. 实测与证据

| 验证 | 修改前 | 修改后 | 证据 |
|---|---|---|---|
| DNS 离线自测 | 7/7，rc=0 | **8/8，rc=0** | `results/evidence/2026-12-18-doubao-dns-exception-contract-selftest.txt` |
| WorkBuddy 边界脚本 | 旧 Linux 复跑 16/17（A4 平台异常子类差异） | **17/17，rc=0** | `results/evidence/2026-12-18-doubao-dns-exception-contract-edge.txt` |
| v0.1 回归 | PASS 8 / SKIP 0 / FAIL 0 | **PASS 8 / SKIP 0 / FAIL 0，rc=0** | `results/evidence/2026-12-18-doubao-dns-exception-contract-verify-v01.txt` |
| 差异检查 | — | `git diff --check` 通过 | 提交前再次复跑 |

WorkBuddy 脚本 A4 已按本任务注明的新契约只接受 `DnsError`，并检查“超长标签”语义；旧实现接受 `UnicodeEncodeError` 的分支已移除。原 `2026-12-17-workbuddy-v02-dns-edge.txt` 和上一轮异常探针均保留为历史证据，没有倒改旧结论。

## 4. 平台与验证边界

- 本轮在云主机 Linux 实测；没有真实 DoH 网络访问、Windows 系统配置或防火墙修改。
- `UnicodeEncodeError` 是 `UnicodeError` 子类，代码按基类捕获，因此同一实现覆盖 WorkBuddy Windows 所见子类与本轮 Linux 所见 `UnicodeError`。
- **Windows 运行时复跑仍待独立验收**：在 Windows 的 `us-env` 目录运行 `python -W error::SyntaxWarning -m us_env.dns`，应为 8/8；再从仓库根目录运行更新后的边界脚本，应为 17/17。不能把本轮 Linux 结果写成 Windows 已验收。
- 本返工只解决异常契约，不声称公网 DoH、Windows DoH 模板、TCP/UDP 53 拦截或 Clash TUN 联调状态发生变化。

## 5. 最终仓库验证

- 快照口径：基线 `b88f6c6` 加本任务全部暂存交付改动；执行时点 **2026-12-18T00:25:44+08:00**。
- `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 63 · 确定问题 0 · 需 Muse 判断 52 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：PASS，rc=0；`git diff --cached --check` 通过。
- 最终看板：**63 任务 / 独立评审完成 36 / 待独立评审 25**；本任务显示 self PASS 39/40、待独立评审，无活跃认领。
- 只暂存本任务授权的 DNS 实现、A4 脚本、结果、自评、三份新证据和看板生成文件。
