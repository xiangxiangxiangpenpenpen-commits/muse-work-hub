# 无密钥、隔离式端到端演练

## 交付

- `tools/e2e_drill.py`：标准库黑盒演练工具；报告只写 stdout，退出码 `0` 表示全部验收断言通过，`1` 表示断言或工具执行失败。
- `docs/PLATFORM_GUIDE.md` §3.5：补充真实 CLI 演练与 `agenthub --selftest` 的职责边界。
- `docs/PLATFORM_QUICKREF.md`：增加一键演练入口及排障说明。
- 本文件及 `.review.md`：真实执行证据、自评和现有网关 GAP。

## 与 `--selftest` 的分工

- `--selftest` 验证模块、内部函数和临时对象行为，适合快速回归。
- `e2e_drill.py` 从当前 HEAD 本地 clone，在隔离目录真实运行 `python -m agenthub.main --once`，覆盖任务扫描 → 离线结果 → fallback 评审 → 自动提交 → 第二轮去重；不调用模块内部函数冒充 CLI 验收。

## 隔离措施

1. `git clone --no-hardlinks` 到系统 `TemporaryDirectory`，只允许 Git `file` 协议。
2. 删除临时仓库 `origin`，`AUTO_PUSH=false`、`AUTO_PULL=false`，禁止交互式凭证提示。
3. 清除 key / token 相关环境，临时 `agent-hub/.env` 不存在；不申请或填写任何 API key。
4. 清空的是**临时 clone** 的 `tasks/`、`results/`，只投放两个离线任务和一个不可 UTF-8 解码的坏任务，避免真实待办进入测试。
5. 报告只写 stdout；临时目录自动删除；真实仓库在演练前后比较全工作树逐文件 SHA-256 和 HEAD。

## 实测命令与结果

在真实仓库只运行了两次以下命令（工具内部再对每份独立临时 clone 各跑两轮真实 CLI）：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/e2e_drill.py
```

两次整套演练结果完全相同：**PASS 14 · FAIL 0 · GAP 1 · EXIT_CODE=0**。完成后回归 `cd agent-hub && python -m agenthub.main --selftest`，实测 **36/36** 通过。单次报告的关键实测：

| 检查 | 实际命令 / 证据 | 结果 |
|---|---|---|
| 隔离 | 本地 clone 后 `git remote` 为空；无 `.env`；仅 file 协议 | PASS |
| 第一轮 CLI | `python -m agenthub.main --once`，`rc=0`；两个 `deepseek` 测试任务实际执行 | PASS |
| 离线结果 | 两个 result 均含“离线模拟输出”；两个 review 首行均为 `VERDICT: REVIEW · 0/40 · none(fallback)` | PASS |
| 自动提交 | 临时仓库产生“处理 2 个任务…`[skip ci]`”提交，含 2 个 result、2 个 review 和 `results/INDEX.md` | PASS |
| 禁止 push | 第一轮输出 `skip(auto_push=false)`，且临时仓库没有 remote | PASS |
| 坏任务隔离 | 输出 `aa-e2e-bad.md` 解析失败；后续正常任务仍生成结果；审计含 `task_skipped` | PASS |
| 坏任务 failed 留档 | 有审计，但没有 `results/failures/aa-e2e-bad.failed.md` | **GAP，见下节** |
| 第二轮 CLI | 同一临时 clone 再跑 `--once`，`rc=0`；A/B 均输出“跳过（结果已存在）” | PASS |
| 第二轮幂等 | 两轮 HEAD 相同、四个结果 / 评审文件 SHA-256 相同，输出“无新产出，跳过 commit” | PASS |
| 清理 | 临时受跟踪文件干净；`TemporaryDirectory` 退出后路径不存在 | PASS |
| 真实仓库不变 | 每次整套演练前后均为 142 个文件项，逐文件哈希一致且 HEAD 相同 | PASS |

第一轮 CLI 输出摘要：

```text
[hub] ERROR aa-e2e-bad.md：任务文件解析失败（已跳过）
[hub] 处理 zz-e2e-offline-a.md → deepseek
[hub] 处理 zz-e2e-offline-b.md → deepseek
[hub] skip(auto_push=false)
```

第二轮 CLI 输出摘要：

```text
[hub] 跳过（结果已存在）：zz-e2e-offline-a.md
[hub] 跳过（结果已存在）：zz-e2e-offline-b.md
[hub] 无新产出，跳过 commit
```

## 现有网关 GAP（只记录，不改网关）

不可解析任务当前会被单文件隔离，且 `agent-hub/data/audit.log.jsonl` 留有 `task_skipped`，但扫描阶段不会生成 `results/failures/*.failed.md`。这不影响后续正常任务，也没有导致本轮 CLI 非零；是否需要额外 failed 文件由 Muse 决定。

**技术建议**：若补 failed 留档，需要同时做幂等，避免同一坏文件每轮都产生新提交。可按“任务路径 + 文件内容 SHA-256”写固定失败文件，内容未变化时不重复提交；坏任务修复后再通过新结果或显式状态迁移关闭失败记录。本任务未修改 `agent-hub/` 或 `design/`。

## 明确未做

- 没有联网、没有调用真实模型、没有真实 push。
- 没有修改或提交真实仓库的临时测试任务；所有测试提交只存在于已清理的临时 clone。
- 没有把 GAP 写成 PASS，也没有为了补缺口擅自改网关。
