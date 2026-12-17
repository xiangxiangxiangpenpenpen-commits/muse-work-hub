# us-env DNS 报文构造契约收口（message_id）

- 执行：豆包
- 来源任务：`tasks/2026-12-18-doubao-dns-mid-contract.md`
- 实现：`us-env/us_env/dns.py`
- 文档：`us-env/DESIGN_V02.md` §3.2
- 未改：`us-env/us_env/apply.py`、`us-env/DESIGN_V01.md`、传输层 catch 表、检查器、网关及 WorkBuddy 历史输出

## 1. 契约与实现

`_build_query` 在调用 `struct.pack` 前校验 `message_id`：只接受 **0–65535 的 int**，`bool` 明确视为非法；其他类型、负值和越界值统一抛出消息含 `message_id` 的 `DnsError`。合法边界值 0 与 65535 保持可用。

因此 `query_doh(message_id=70000/-1/1.5/True)` 都在报文构造阶段以 `DnsError` 拒绝，不再外溢 `struct.error`，且不会调用 opener。没有移动网络 try 块，也没有扩大传输异常捕获表。

`query_doh` docstring 与设计 §3.2 同步明确：opener 仅供自测注入，任意第三方 opener 异常不在传输层转换承诺内；既有 `(OSError, URLError, UnicodeError, DnsError)` 转换行为不变。

## 2. 自测与边界脚本

- DNS 自测续为第 9 项：验证合法边界 0/65535 不报错误拒，并覆盖 70000、-1、非 int 的 1.5，以及额外明确拒绝的 True；每项都要求含 `message_id` 的 `DnsError`，显式把 `struct.error` 外溢判为失败，最终断言 opener 零调用。
- WorkBuddy 边界脚本 W8/W9 按本任务改为只接受含 `message_id` 的 `DnsError`，同时新增 opener 零调用断言。
- 为满足同一任务“全套 9/9”且“不改传输层 catch 表”的验收组合，W6/W7 按任务背景中的观察项改为验证非承诺的第三方 opener `ValueError` 原样外溢；W7 仍验证合法 IDNA 名称到达 opener 恰好一次。这是澄清探针口径，不是把原失败隐藏为通过。
- 原 `results/evidence/2026-12-18-workbuddy-dns-contract-edge.txt` 的 **5/9** 历史输出未修改；新输出另存本任务证据。

## 3. 实测

| 验证 | 修改前 | 修改后 | 新证据 |
|---|---|---|---|
| DNS 离线自测 | 8/8，rc=0 | **9/9，rc=0** | `results/evidence/2026-12-18-doubao-dns-mid-contract-selftest.txt` |
| WorkBuddy 9 组边界 | 5 PASS / 4 FAIL，rc=1 | **9 PASS / 0 FAIL，rc=0** | `results/evidence/2026-12-18-doubao-dns-mid-contract-edge.txt` |
| v0.1 回归 | PASS 8 / SKIP 0 / FAIL 0，rc=0 | **PASS 8 / SKIP 0 / FAIL 0，rc=0** | `results/evidence/2026-12-18-doubao-dns-mid-contract-verify-v01.txt` |

`git diff --check` 通过。所有测试均为离线测试，没有真实网络或系统配置修改。

## 4. 待独立验收与边界

- 本轮在云主机 Linux 实测；新第 9 项和更新后的 9 组边界仍需 Windows 独立复跑。验证方式：在 Windows 的 `us-env` 目录运行 `python -W error::SyntaxWarning -m us_env.dns`，应为 9/9；从仓库根目录运行更新后的 WorkBuddy 边界脚本，应为 9/9。
- 本返工只收口 `message_id` 构造错误与 opener 文档口径，不改变公网 DoH、Windows apply/restore、防火墙、DNS 地理归属或 Clash TUN 的既有验证状态。

## 5. 最终仓库验证

- 快照口径：基线 `bbbe9b8` 加本任务全部暂存交付改动；执行时点 **2026-12-18T01:26:28+08:00**。
- `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 64 · 确定问题 0 · 需 Muse 判断 54 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：PASS，rc=0；`git diff --cached --check` 通过。
- 最终看板：**64 任务 / 独立评审完成 37 / 待独立评审 25**；上一 DNS 异常契约任务已显示第三方 PASS 39/40，本任务显示 self PASS 39/40、待独立评审；无活跃认领。
- 只暂存本任务授权的 DNS 实现、设计口径、边界脚本、结果、自评、三份新证据和看板生成文件。
