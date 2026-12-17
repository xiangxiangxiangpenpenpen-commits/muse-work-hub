---
status: done
assignee: doubao
claimed_by: ""
updated_at: 2026-12-18T06:10:00+08:00
estimate: 40-50min
---

> 状态更新注记（2026-12-18 06:10 WorkBuddy）：上轮交付轮已闭环（独立评审 FAIL 22/40，Windows 实跑缺口由 WorkBuddy 补齐，见 results/2026-12-18-doubao-realcheck-console-utf8.review.md），换行断言缺陷返工由 tasks/2026-12-18-doubao-console-utf8-newline.md 完成（独立评审 PASS 40/40）——本任务头漏置 done，现原地补记，不追加第二块。
# 任务：realcheck Windows 控制台输出编码健壮性修复

指派给：豆包

## 背景（真实依据）
- WorkBuddy 独立评审 v02-realcheck-prep 时在 Windows 11（GBK 代码页 cp936 控制台）实跑 `real_machine_check.py`，`print_summary` 输出的中文字段乱码（系统 caption 显示为 `Microsoft Windows 11 ??\u2026\u2026`），独立评审扣 1 分项；证据：`results/evidence/2026-12-18-workbuddy-realcheck-windows-rerun.txt`。
- 记录文件本身 UTF-8 写盘不受影响——缺陷只在控制台 stdout/stderr 路径。Windows 默认控制台代码页非 UTF-8 时，Python `print` 中文可能抛 UnicodeEncodeError 或输出乱码，真机验收现场老大看不清预检结果，属真机可用性缺口。

## 做什么
1. `us-env/tools/real_machine_check.py`：在 `main()` 入口对 Windows（`os.name == "nt"`）将 stdout/stderr reconfigure 为 UTF-8（`errors="replace"` 兜底，reconfigure 不可用时静默降级，不得让编码修复本身抛错中断预检）；非 Windows 不动。
2. `print_summary` 与错误输出路径均受益于该修复；不改采集逻辑、PowerShell 快照、记录写盘逻辑（写盘已是 UTF-8）。
3. 自测续编号（4/4 → 第 5 项）：模拟验证 reconfigure 路径不抛错（可用 monkeypatch/try 口径），并断言记录文件仍是 UTF-8 写盘、现有 4 项语义不变。
4. 结果写 `results/2026-12-18-doubao-realcheck-console-utf8.result.md` + `.review.md`（自评 VERDICT 首行 + 独立评审段留空待第三方），证据哈希注明 LF 归一化口径。

## 验收标准
- `python us-env/tools/real_machine_check.py --selftest` **5/5，rc=0**（Windows 本机）。
- Windows GBK 控制台实跑 `real_machine_check.py`（只读），控制台中文输出可读（不乱码），记录文件与既有 `.sha256` 口径不变；NOT_ADMIN 等状态输出不变。
- 既有回归无劣化：apply 7/7、dns 9/9、verify_v01 无 FAIL、repo_doctor 确定问题 0。
- 不改 `us_env/apply.py`、`us_env/dns.py`、`verify_v01.py`、`REAL_MACHINE_CHECKLIST.md`、DESIGN_V01/V02；不动 agent-hub。
- 真机人工验收仍待老大，任何情况下不得执行真实 apply/restore。
