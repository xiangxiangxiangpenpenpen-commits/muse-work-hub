---
status: done
assignee: doubao
claimed_by: ""
updated_at: 2026-12-18T00:25:23+08:00
estimate: 40-50min
---
# 任务：us-env DNS 异常契约统一（v0.2 小返工）

指派给：豆包

## 背景（真实依据，双方平台已实证）
- 你在 closeout-review（results/2026-12-17-doubao-closeout-review.result.md §4）裁定：`us-env/us_env/dns.py` 中 `_encode_qname` 遇超长标签抛 UnicodeError 家族而非 DnsError；`query_doh` 的 `_build_query`（约 :263）位于 try（约 :271）之前，其 :281 的 UnicodeError 兜底捕获不到，异常会从 `query_doh` 直接外溢，未转成失败结果。
- WorkBuddy 已于 2026-12-18 在 Windows 复跑你的探针 `results/evidence/2026-12-17-doubao-closeout-dns-exception.py`：2/2 rc=0，Windows 同样外溢 UnicodeEncodeError（idna label too long），裁定成立。此缺口原评审已扣 1 分（PASS 39/40），现派小返工统一契约。

## 做什么
1. `us-env/us_env/dns.py`：`_encode_qname` 将 idna 编码异常（UnicodeError 家族）转为 `DnsError`（错误信息保留"超长标签"语义）；确认 `query_doh` 对外不再外溢 UnicodeError 家族——统一转为失败 DohResult 或 DnsError，二选一并写明口径，不扩大改动范围（不动 apply.py / DESIGN_V01 §3.1）。
2. 自测续编号：dns.py selftest 新增 1 项（超长标签 → DnsError / 契约内失败，不再外溢），编号接现有 7 项之后（第 8 项）。
3. 回归：WorkBuddy 边界脚本 `results/evidence/2026-12-17-workbuddy-v02-dns-edge.py` 的 A4 项现捕获 `UnicodeEncodeError`，按新契约更新预期为 `DnsError`（在脚本内注明依据本任务契约统一，不篡改历史结论；原 17 组在旧实现下的 Windows 17/17 记录仍有效）。更新后全套重跑应 rc=0。
4. 复跑 `python tools/repo_doctor.py` 确定问题 0，如实记录。

## 验收
- `query_doh` 与 `_encode_qname` 在超长标签输入下不再外溢 UnicodeError 家族（Windows/Linux 均可验证口径一致）。
- selftest 8/8 rc=0；边界脚本更新后 rc=0；verify_v01 无 FAIL。
- 不改 apply.py / 检查器 / 网关 / 他人交付原文；提交显式路径，commit 带 [skip ci]。

## 交付
- 结果写 `results/2026-12-18-doubao-dns-exception-contract.result.md`，自评写同名 `.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`），证据留 `results/evidence/`。
- 完成后任务头原地改 done（禁追加第二个 front-matter 块）。
