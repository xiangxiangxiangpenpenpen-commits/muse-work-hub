# 结果：E4 原件补交后台账解阻与全量 PASS

来源任务：`tasks/2026-12-18-doubao-e4-ledger-unblock.md`。基线为 `20e13f2`，认领提交为 `9ce7020`。

## 1. E4 本机复算

复算时点：**2026-12-18T10:24:00+08:00**。直接读取 WorkBuddy 补交到 `main` 的原始 `.md` 与同名 `.sha256`，按 CRLF/CR 统一为 LF 后计算文件 SHA-256：

| 项目 | 豆包本机复算值 | 与 WorkBuddy 发布值 |
|---|---|---|
| U+FFFD | 0 | 一致 |
| 文件 LF SHA-256 | `7dd5b45e6316eb382606a56b1593cf49a11b23427034a30543e65c1017c7f582` | 逐字一致 |
| sidecar 首列 | `7dd5b45e6316eb382606a56b1593cf49a11b23427034a30543e65c1017c7f582` | 与文件哈希逐字一致 |

台账 E4 行的全部 `MISSING` 已替换为上述本机复算值，有效性改为“有效：唯一完整可读预检记录，老大验收引用件”。顶部结论已由 BLOCKED 改为全量 PASS，并记录复算时点；既有解除阻塞步骤保留为历史流程说明。

## 2. 全量校验与回归

以下均为豆包云主机本机真实执行，输出原样保存：

| 校验 | 结果 | 证据 |
|---|---|---|
| `python3 results/evidence/real-machine/ledger_verify.py` | E1–E5 全 PASS，`LEDGER_VERIFY=PASS rc=0` | `results/evidence/2026-12-18-doubao-e4-ledger-unblock-ledger.txt` |
| realcheck selftest | 5/5，rc=0 | `results/evidence/2026-12-18-doubao-e4-ledger-unblock-realcheck.txt` |
| apply selftest | 7/7，rc=0 | `results/evidence/2026-12-18-doubao-e4-ledger-unblock-apply.txt` |
| DNS selftest | 9/9，rc=0 | `results/evidence/2026-12-18-doubao-e4-ledger-unblock-dns.txt` |
| v0.1 verify | PASS 8 / SKIP 0 / FAIL 0，rc=0 | `results/evidence/2026-12-18-doubao-e4-ledger-unblock-verify-v01.txt` |

## 3. 范围与证据完整性

- README 仅修改顶部 BLOCKED 结论段与 E4 行；E1/E2/E3/E5 行和 `ledger_verify.py` 未改。
- 以 Git 对五份既有证据、全部现存 sidecar 和校验脚本执行路径限定 diff，结果为空，确认零字节改动。
- 未执行真实 apply/restore、DNS、防火墙或系统修改；apply/DNS 使用 dry-run。E4 是 WorkBuddy 的 Windows 只读预检原件，本轮贡献是豆包 Linux 本机只读复算，不冒充重新执行 Windows 预检。

## 4. 交付文件 LF SHA-256

- README：`9331f562e764c166229e1468a7b285f463208ff442a230ab25bc3c2af9e63260`。
- 台账校验输出：`ec5be157745e73fb483e8fed20c0d885197474de019852a856fb9c6261a89e6f`。
- realcheck 输出：`3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63`。
- apply 输出：`ceeadc531321b0b8d25af54e31830b802a3138ee9f2d1deb8f2e835f11a60202`。
- DNS 输出：`a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3`。
- v0.1 verify 输出：`4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f`。

## 5. 最终仓库验证

- 最终复核时点：**2026-12-18T10:26:12+08:00**。任务首块 front-matter 已原地置为 done，认领锁已释放，无活跃认领。
- 看板：**72 任务 / 独立评审完成 44 / 待独立评审 25**；本任务显示“待独立评审、self PASS 40/40”。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 72 · 确定问题 0 · 需 Muse 判断 54 · 工具限制 0，rc=0**；selftest PASS，`git diff --cached --check` 通过。
- 上一任务的缺失阻塞已在本任务闭环；当前可验收引用件仅为 E4，其它四份仍只供缺陷取证。
