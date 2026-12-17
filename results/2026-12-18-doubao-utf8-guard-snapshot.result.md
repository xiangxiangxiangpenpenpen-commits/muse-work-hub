# 结果：UTF-8 平台守卫与快照中文采集修复

来源任务：`tasks/2026-12-18-doubao-utf8-guard-snapshot.md`；认领提交：`e0d5e5e`。

## 1. 根因与最小修复

### 复核脚本平台守卫

- 修改 `results/evidence/2026-12-18-doubao-utf8-chain-review.py` 的 verify 末项断言。
- 依据 `verify_v01.check_tkinter` 的真实逻辑，在同一解释器中尝试 `import tkinter`：可导入时期望 `PASS 8 / SKIP 0 / FAIL 0`，不可导入时期望 `PASS 7 / SKIP 1 / FAIL 0`。
- 注释已说明依据；没有笼统接受其它 SKIP/FAIL 组合。Linux 实跑 `ALL_REVIEW_CHECKS=PASS`，Windows 留给 WorkBuddy 独立复验。

### PowerShell 快照中文采集

- 根因环节：原 `subprocess.run(..., text=True, errors="replace")` 未指定编码，会按系统区域代码页解码；一旦子进程字节与该代码页不一致，替换字符在 JSON 解析和 UTF-8 写盘前已不可逆生成。
- `POWERSHELL_SNAPSHOT` 现在仅在本次子进程设置无 BOM UTF-8：`[Console]::OutputEncoding` 与 `$OutputEncoding` 均使用 `UTF8Encoding($false)`，不修改持久系统配置。
- Python 同步改为 `text=True, encoding="utf-8", errors="strict"`。若输出不符合约定编码，会明确失败并由预检降级记录，不再用 `replace` 静默制造 U+FFFD。
- 快照增加 `text_encoding=utf-8`、`decode_errors=strict` 元数据；记录说明改为“显式 UTF-8 strict 解码文本”。记录仍由 `create_record` 以 UTF-8/LF 写入，sidecar 仍为 LF 归一化 SHA-256，算法未变。
- 改动只涉及只读快照加载、对应自测和记录说明；未触碰真实 apply/restore、DNS、防火墙或系统修改路径。

## 2. 本机真实执行结果

| 验证 | 结果 |
|---|---|
| 合成 UTF-8 字节探针 | rc=0；快照与记录中的“中文系统合成探针/中文网卡合成探针”均可读，U+FFFD=0，sidecar 一致 |
| realcheck selftest | **5/5，rc=0**；自测内部覆盖显式编码参数、中文 JSON、快照、记录和 sidecar |
| apply selftest | **7/7，rc=0** |
| DNS selftest | **9/9，rc=0** |
| verify_v01 | **PASS 8 / SKIP 0 / FAIL 0，rc=0** |
| 原证据链复核脚本 | **ALL_REVIEW_CHECKS=PASS，rc=0** |

合成探针只用本地 Python 替代 PowerShell 输出固定 UTF-8 字节；其 `NOT_ADMIN` 也是注入条件，不是 Windows 或真实系统验收。生成记录的 LF SHA-256 为 `1c728f0686960fe9f8a75034e5d08b7ecf9c21ac3b2dd42efa5dc4a73c4cefda`。

## 3. 改动文件与证据哈希（CRLF/CR 统一为 LF 后的 SHA-256）

| 文件 | SHA-256 |
|---|---|
| `us-env/tools/real_machine_check.py` | `2c2094dbadc5a22d34750c206752cb35ac02a7d797e4c7b509f9bd5a4ea430e6` |
| `results/evidence/2026-12-18-doubao-utf8-chain-review.py` | `0ef71fe5c4a440dff3f2e5894c43a59cc78b7dbf8eba2d52bed65f9bf3dda6ab` |
| `results/evidence/2026-12-18-doubao-utf8-guard-snapshot-probe.py` | `727082236039fbc62f8fb97a167a15e8be3a0b5a8b245dec06bf741a1804fba2` |
| `results/evidence/2026-12-18-doubao-utf8-guard-snapshot-probe.txt` | `37d5bac06a906f437f05c785317205277fc4c3bddb36f395314858b1dd144733` |
| `results/evidence/2026-12-18-doubao-utf8-guard-snapshot-selftest.txt` | `3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63` |
| `results/evidence/2026-12-18-doubao-utf8-guard-snapshot-apply.txt` | `ceeadc531321b0b8d25af54e31830b802a3138ee9f2d1deb8f2e835f11a60202` |
| `results/evidence/2026-12-18-doubao-utf8-guard-snapshot-dns.txt` | `a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3` |
| `results/evidence/2026-12-18-doubao-utf8-guard-snapshot-verify-v01.txt` | `4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f` |
| `results/evidence/2026-12-18-doubao-utf8-guard-snapshot-chain-review.txt` | `f33d43d25aa00e1e7506965c926342372fc13c4bec4e7c6178b212808fa39c5e` |

## 4. 边界与独立复验方式

- 本轮没有 Windows 执行通道，未声称完成 Windows PowerShell 真机复验；Linux 结果仅证明显式解码、记录和回归逻辑。
- WorkBuddy 可在 Windows 运行 `python results/evidence/2026-12-18-doubao-utf8-chain-review.py`，并重新执行只读 realcheck 预检，检查新快照元数据、中文内容、U+FFFD 数量和 sidecar。
- 历史含 U+FFFD 的记录保持原样，本修复不承诺恢复已丢失文本；真实 apply/restore 与七类人工验收仍未执行。

## 5. 最终仓库验证

- 快照口径：认领 `e0d5e5e` 加本轮两处实现/复核脚本修改、探针与六份输出、结果/自评、任务状态、释放锁和看板；最终复核时点 **2026-12-18T07:26:45+08:00**。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 70 · 确定问题 0 · 需 Muse 判断 54 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：**REPO_DOCTOR_SELFTEST=PASS，rc=0**；`git diff --cached --check` 通过，无活跃认领。
- 看板：**70 任务 / 独立评审完成 42 / 待独立评审 25**；本任务显示 **待独立评审、self PASS 39/40**。
- 本任务首块 front-matter 已原地置为 `status: done`，未追加第二块；认领锁已释放。
