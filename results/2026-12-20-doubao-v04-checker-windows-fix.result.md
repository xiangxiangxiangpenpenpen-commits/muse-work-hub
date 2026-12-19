# 任务结果：五项计数校验器 Windows 跨平台路径修复

来源任务：`tasks/2026-12-20-doubao-v04-checker-windows-fix.md`
执行：doubao
基线：`6758f4f`；被修复校验器：`results/evidence/2026-12-20-doubao-v04-count-fix-check.py`

## 1. 最小修复

按独立复现，将两处传给 Git 的仓库相对路径统一为正斜杠：

- `git show` 对象路径：`prior_result.relative_to(ROOT)` → `prior_result.relative_to(ROOT).as_posix()`。
- `git diff --numstat` 路径参数：`str(prior_result.relative_to(ROOT))` → `prior_result.relative_to(ROOT).as_posix()`。

同文件其余 Git 参数已检查：`REL` 和 `us-env/us_env`、`us-env/tools`、`us-env` 均为正斜杠字面量；`ROOT` 仅用于 `cwd` 和本地文件访问，保留操作系统原生路径是正确的。没有其它需要修复的 Git 对象路径拼接。

## 2. 断言语义保持不变

静态差异证明只有上述两处路径表达式变化；43 项 CHECK 的调用数量、命名断言清单及顺序不变，`BASE = "21d950e"`、`TASK_BASE = "ccce157"` 不变，所有判定条件和被校验对象均未修改。没有为通过校验而放宽快照范围或改动设计、历史结果、历史证据。

## 3. Linux 重放证据

证据脚本：`results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py`。

- 静态与 Git 路径检查：**13/13 PASS，failures=0**。
- 在 `cd07e79` 原交付快照的临时 Git 工作树中，仅覆盖修复后的校验器并完整复跑：**43/43 PASS，failures=0，RC=0**。
- 使用历史快照是因为当前 `HEAD` 已插入后续 `apply-gap1-gap2` 产品提交；直接以当前 `HEAD` 运行原校验器，会触发独立评审已裁定的两个快照时点依赖项。未改变这两项断言来制造全绿。
- 临时工作树已删除；本轮未修改 `us-env/` 产品代码、设计文档或 `agent-hub/`，无联网、安装或系统修改。

Linux 重放命令：仓库根目录执行 `python3 results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py`。

## 4. 平台边界与独立验证方式

**Windows 复跑待独立方。** 本轮证据只证明路径表达修复、Linux 历史快照零回归及 Windows 路径归一规则的离线语义，不冒充 Windows 原生通过。

独立方可在 Windows 仓库根目录运行同一证据脚本；它会生成 `cd07e79` 临时工作树、覆盖当前修复后的校验器、执行完整 43 项校验并自动清理。预期静态检查 13/13、历史快照 43/43、RC=0；实际结果以独立方入库证据为准。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-20-doubao-v04-count-fix-check.py` | 94 | `4ffafa339257641ab81f918aa07cb96774087446e47add501fcd5865855eb2f4` |
| `results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py` | 81 | `b268f18f5a5abd204ee27337cd2414e229d76c63468e3f94aaee0c7c1e1f452d` |
| `results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.txt` | 82 | `ec8efd7cadf3c4ba31dd6e7303d2cd5832d79a6351dccbd1738a41ebf9d20f1b` |

哈希均按 LF 换行字节计算。结论：独立评审指出的 Windows 路径必挂缺陷已按最小范围修复，等待 Windows 原生独立复跑闭环。
