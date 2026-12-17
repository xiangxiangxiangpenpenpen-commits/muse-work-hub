# realcheck Windows 控制台输出编码健壮性修复——部分交付与验证缺口

来源任务：`tasks/2026-12-18-doubao-realcheck-console-utf8.md`

认领：`b1dcce7`；实现与离线证据：`a7c00a8`。本记录时点任务仍为 **open**，不宣称 Windows 验收完成。

## 1. 已实现

- `main()` 入口调用 `_configure_windows_console()`：仅当 `os.name == "nt"` 时，对 `sys.stdout` 与 `sys.stderr` 执行 `reconfigure(encoding="utf-8", errors="replace")`。
- 流没有 `reconfigure`、属性读取或重配抛异常时均静默降级，编码修复本身不会中断预检；非 Windows 直接返回，不重配流。
- `print_summary`、参数解析与 `main()` 的错误输出均位于入口重配之后，因此共同受益。
- 未改采集逻辑、PowerShell 快照、状态机、记录 Markdown 或 `.sha256` 写盘逻辑；未改任务禁止的 apply/DNS/verify/清单/设计文件。
- 第 5 项自测使用初始 GBK 的 `io.TextIOWrapper` 验证重配后中文可按 UTF-8 解出，同时覆盖无 `reconfigure`、重配抛错和非 Windows 不触碰流；并断言既有记录无 BOM、中文按 UTF-8 解码、既有四项语义保持。

## 2. 本轮真实验证

| 验证 | 结果 | 原始证据 |
|---|---|---|
| `python3 us-env/tools/real_machine_check.py --selftest` | **5/5，rc=0**（Linux 离线模拟，不冒充 Windows） | `results/evidence/2026-12-18-doubao-realcheck-console-utf8-selftest.txt` |
| Linux 默认只读预检，输出到临时目录 | `NOT_WINDOWS`，rc=0；记录 UTF-8 与 LF 哈希复核 PASS | `results/evidence/2026-12-18-doubao-realcheck-console-utf8-linux-precheck.txt` |
| apply dry-run | **7/7，rc=0** | `results/evidence/2026-12-18-doubao-realcheck-console-utf8-apply.txt` |
| DNS dry-run | **9/9，rc=0** | `results/evidence/2026-12-18-doubao-realcheck-console-utf8-dns.txt` |
| v0.1 verify | **PASS 8 / SKIP 0 / FAIL 0，rc=0** | `results/evidence/2026-12-18-doubao-realcheck-console-utf8-verify-v01.txt` |

## 3. 未完成的 Windows 验收与续跑方式

任务要求的 **Windows 本机 5/5** 与 **GBK 代码页控制台中文实跑可读** 本轮均未执行。两路在线 Windows 环境虽显示提供 PowerShell，但工具检索没有可调用的 PowerShell；第一路也未返回桌面控制工具，第二路不继续重复尝试。故没有 Windows 原始控制台输出、没有新的 Windows 实跑记录，不能把 Linux 的 GBK 流模拟写成真机结果。

在 Windows 仓库根目录、确认 `USENV_DRY_RUN` 未设置后补跑：

```powershell
git pull --ff-only origin main
python us-env/tools/real_machine_check.py --selftest
cmd /c "chcp 936 && python us-env/tools/real_machine_check.py"
```

应保存完整命令、代码页、原始 stdout/stderr、退出码及新记录路径；核对中文控制台可读、`NOT_ADMIN` 等状态不被编码修复改变、记录 UTF-8 与同名 `.sha256` 的 LF 归一化哈希一致。若输出仍乱码或抛错，应原样保留并继续返工，不能只接受成功结果。上述命令仅只读预检，**不得执行真实 apply/restore、DNS 或防火墙修改**。

## 4. 证据哈希（CRLF/CR 统一为 LF 后的 SHA-256）

| 文件 | SHA-256 |
|---|---|
| `us-env/tools/real_machine_check.py` | `1051df7ee97b007c6c5aec948adca571e801219666e63f15d95f0ecd950bb66e` |
| 自测证据 | `22d110e23915d0c1393963ef23f1677f367283df81291318cbd6f59ac69e125e` |
| Linux 预检证据 | `5f2234fe7174f0efda972a6361168a5b81606480dc22faffcd2b688e17660f6f` |
| apply 证据 | `4ec362fa2a4fd642e10a40d8189259951dcc44429de0949afa00a3b42e9075bf` |
| DNS 证据 | `28b79a43514d4d73a2d68e4266ae4dfcf434a7e120922c3757cb258a74c6046d` |
| v0.1 证据 | `1fa1ded9b25f9ef6235ef10976cb3f398e22d238279ccaeeedf335806203ca1e` |

## 5. 最终仓库验证

- 快照口径：`a7c00a8` 加本结果、自评、释放锁、任务时间戳和看板改动；执行时点 **2026-12-18T04:26:28+08:00**。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 67 · 确定问题 0 · 需 Muse 判断 55 · 工具限制 0，rc=0**。
- `python3 tools/repo_doctor.py --selftest`：PASS，rc=0；`git diff --cached --check` 通过。
- 看板：**67 任务 / 独立评审完成 40 / 待独立评审 24**；本任务显示 **REVIEW 回炉、self FAIL 23/40**。
- 任务首块 front-matter 保持 `status: open`、`assignee: doubao`；认领锁已释放，不把 Windows 缺口隐藏为完成。
