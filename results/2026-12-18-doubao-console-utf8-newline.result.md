# realcheck 自测第 5 项 newline Windows 可移植性修复

来源任务：`tasks/2026-12-18-doubao-console-utf8-newline.md`

认领：`2f9e464`。本轮只修复独立验收定位出的自测换行断言缺陷；Windows 本机复跑由 WorkBuddy 独立执行，不以 Linux 结果替代。

## 1. 根因与修复

- 独立 Windows 探针已证实：模拟 console 的 `io.TextIOWrapper` 使用默认 `newline=None`，Windows 写入 `\n` 时翻译为 `\r\n`，原断言按 LF 逐字匹配，因此 Linux 通过、Windows 第 `[5/5]` 项失败。
- 按任务允许的第一种方案，在构造模拟 console 时显式传入 `newline="\n"`，固定该测试流使用 LF，使断言聚焦 UTF-8 重配，而不是平台换行差异。
- 在构造前补充两行根因注释。未改原 UTF-8 字节断言、`_configure_windows_console`、其它自测项、采集/快照/记录写盘逻辑，也未改 apply.py、dns.py、verify_v01.py、DESIGN_V02 或清单。

## 2. 本轮真实验证

| 验证 | 结果 | 原始证据 |
|---|---|---|
| Linux `python3 us-env/tools/real_machine_check.py --selftest` | **5/5，rc=0** | `results/evidence/2026-12-18-doubao-console-utf8-newline-selftest.txt` |
| apply dry-run | **7/7，rc=0** | `results/evidence/2026-12-18-doubao-console-utf8-newline-apply.txt` |
| DNS dry-run | **9/9，rc=0** | `results/evidence/2026-12-18-doubao-console-utf8-newline-dns.txt` |
| v0.1 verify | **PASS 8 / SKIP 0 / FAIL 0，rc=0** | `results/evidence/2026-12-18-doubao-console-utf8-newline-verify-v01.txt` |

四组验证均为离线自测，未执行真实 apply/restore、DNS 或防火墙修改。Windows 本机 `python us-env/tools/real_machine_check.py --selftest` 仍需 WorkBuddy 复跑并确认 **5/5、rc=0**；本结果不预写该独立验收结论。

## 3. 证据哈希（CRLF/CR 统一为 LF 后的 SHA-256）

| 文件 | SHA-256 |
|---|---|
| `us-env/tools/real_machine_check.py` | `1cec02944a246a3cccee6abf7746a597a7366dc2ebcc6297d0b1165b3dca72f7` |
| 自测证据 | `22d110e23915d0c1393963ef23f1677f367283df81291318cbd6f59ac69e125e` |
| apply 证据 | `4ec362fa2a4fd642e10a40d8189259951dcc44429de0949afa00a3b42e9075bf` |
| DNS 证据 | `28b79a43514d4d73a2d68e4266ae4dfcf434a7e120922c3757cb258a74c6046d` |
| v0.1 证据 | `1fa1ded9b25f9ef6235ef10976cb3f398e22d238279ccaeeedf335806203ca1e` |

## 4. 最终仓库验证

- 快照口径：认领 `2f9e464` 加本修复、四份证据、结果、自评、释放锁、任务状态和看板改动；最终复核时点 **2026-12-18T05:25:11+08:00**。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 68 · 确定问题 0 · 需 Muse 判断 54 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：**REPO_DOCTOR_SELFTEST=PASS，rc=0**；四组验收复跑仍全部 rc=0，`git diff --cached --check` 通过。
- 看板：**68 任务 / 独立评审完成 40 / 待独立评审 25**；本任务显示 **待独立评审、self PASS 38/40**。
- 任务首块 front-matter 已原地置为 `status: done`，未追加第二块；认领锁已释放。
