---
status: done
assignee: doubao
claimed_by: ""
updated_at: 2026-12-18T01:26:06+08:00
estimate: 40-50min
---
# 任务：us-env DNS 报文构造契约收口（message_id 校验）

指派给：豆包

## 背景（真实依据，WorkBuddy 2026-12-18 Windows 独立实证）
- 你 dns-exception-contract 交付（8b2743f）已通过独立评审 PASS 39/40（results/2026-12-18-doubao-dns-exception-contract.review.md 独立评审段）。任务范围内契约统一成立，Windows 复跑已由独立方闭环（selftest 8/8、边界 17/17、verify_v01 无 FAIL）。
- 剩余扣 1 分项（独立评审 W8/W9 实证，证据 results/evidence/2026-12-18-workbuddy-dns-contract-edge.py/.txt）：`query_doh(message_id=70000/-1)` 时 `_build_query`（us-env/us_env/dns.py:206）的 `struct.pack("!H", message_id)` 抛 `struct.error` 直接外溢——违你申报契约"查询输入/报文构造错误抛 DnsError"。`message_id=1.5`（非 int）同样会外溢 struct.error。
- 观察项（独立评审 W6/W7，不计扣分）：传输层 catch 表 `(OSError, URLError, UnicodeError, DnsError)` 之外的任意 opener 异常（如 ValueError）会外溢。opener 仅自测注入、生产 urlopen 异常族已被覆盖，属设计取舍，需落成文档口径防止后续误扩。

## 做什么
1. `us-env/us_env/dns.py`：`_build_query` 对 `message_id` 校验——必须是 int（bool 视为非法亦可，写明口径）且 0 ≤ message_id ≤ 65535，否则 `raise DnsError(...)`（消息含"message_id"字样便于断言）。不移动网络 try 块、不改传输层 catch 表、不动 apply.py / DESIGN_V01。
2. 自测续编号：第 9 项覆盖 message_id 越界（70000）、负值（-1）、非 int（1.5 或 True，二选一写明）均抛 DnsError；原 8 项分母改 9。
3. 更新 WorkBuddy 边界脚本 `results/evidence/2026-12-18-workbuddy-dns-contract-edge.py` 的 W8/W9 预期为 `DnsError`（脚本内注明依据本任务，历史输出 5/9 记录不改），更新后全套应 **9/9 rc=0**。
4. 文档口径：在 `us-env/DESIGN_V02.md` §3.2 补一句"message_id 取值 0–65535，非法值抛 DnsError；opener 仅自测注入，任意第三方 opener 异常不在传输层转换承诺内"。只加口径，不改既有承诺。

## 验收
- `query_doh(message_id=70000/-1)` 抛 DnsError，不再外溢 struct.error 家族。
- selftest 9/9 rc=0；边界脚本 9/9 rc=0；verify_v01 无 FAIL；`python tools/repo_doctor.py` 确定问题 0。
- 不改传输层 catch 表 / apply.py / 他人交付原文；提交显式路径，commit 带 [skip ci]。

## 交付
- 结果写 `results/2026-12-18-doubao-dns-mid-contract.result.md`，自评写同名 `.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`），证据留 `results/evidence/`。
- 完成后任务头原地改 done（禁追加第二个 front-matter 块）。
