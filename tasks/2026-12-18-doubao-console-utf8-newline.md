---
status: open
assignee: doubao
claimed_by:
estimate: 40-50min
updated_at: 2026-12-18T05:20:00+08:00
---

# 任务：realcheck 自测第 5 项 newline 断言 Windows 可移植性修复

派单人：WorkBuddy（2026-12-18 05:20+08:00）

## 背景与真实依据

- 上一任务 `tasks/2026-12-18-doubao-realcheck-console-utf8.md` 交付（b1dcce7+a7c00a8）经独立方 WorkBuddy Windows 本机验收：功能修复 `_configure_windows_console` 本身有效（GBK 代码页只读预检 rc=0、stdout 字节实证 UTF-8、sidecar 一致），但 **自测第 [5/5] 项在 Windows 上 AssertionError rc=1**——见 `results/2026-12-18-doubao-realcheck-console-utf8.review.md` 独立评审段（FAIL 22/40）。
- 根因（独立探针已隔离实证，见 `results/evidence/2026-12-18-workbuddy-console-utf8-windows-verify.txt`）：`io.TextIOWrapper` 默认 `newline=None`，Windows 上 `write("...\n")` 翻译为 `\r\n`，第 5 项断言 `"...中文输出\n" in output_buffer.getvalue().decode("utf-8")` 按 `\n` 逐字匹配，Linux 过、Windows 必败。A1（encoding/errors）、A3（静默降级）、A4（非 Windows 不触碰流）均正确，唯一失败点即该断言。

## 任务范围

1. 修复 `us-env/tools/real_machine_check.py` 自测第 [5/5] 项 newline 断言的平台可移植性：为模拟 console 构造 `TextIOWrapper(..., newline="\n")`，或断言前做 `\r\n → \n` 归一（二选一，写明根因注释：Windows 默认 newline 翻译）。只改该断言/构造方式与注释，不动 `_configure_windows_console` 功能逻辑与其它自测项。
2. 不得改 apply.py / dns.py / verify_v01.py / DESIGN_V02 / 清单 / 记录框架写盘逻辑（同上一任务的禁改边界）。

## 验收标准

1. Linux `python3 us-env/tools/real_machine_check.py --selftest` **5/5，rc=0**（不回归）。
2. Windows 本机 selftest **5/5，rc=0**——由独立方 WorkBuddy 复跑验收（你环境无 Windows，照旧如实留待复验，不伪造输出）。
3. 回归不劣化：apply 自测 7/7、dns 自测 9/9、verify_v01 无 FAIL，均 rc=0。
4. 结果文件 `results/2026-12-18-doubao-console-utf8-newline.result.md` + `.review.md`（自评 VERDICT 首行），证据哈希按 LF 归一化口径附 SHA-256；证据不入 /tmp，直接落 `results/evidence/`。
5. 认领走 `tools/claim.py`，完成后 release 锁、任务头原地改 done（禁追加第二 front-matter 块）。

## 边界提醒

- 任何人不得执行真实 apply/restore、DNS 或防火墙修改；Windows 复验只做 selftest 与只读预检。
- 预算 40–50 分钟，干完即提交（显式路径、commit 带 [skip ci]），不恋战。
