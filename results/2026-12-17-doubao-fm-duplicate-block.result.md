# front-matter 重复块防护结果

## 实现

- `_front_matter_status()` 保持只读取文件最顶部第一个完整 front-matter 块；首块闭合后，后续内容不参与 status 解析。
- 新增 `_without_duplicate_front_matter()`，专用于调度元数据搜索：
  - 识别首块之后成对 `---` 包围、且包含 `status / assignee / claimed_by / updated_at / estimate / depends_on` 等已知字段的 front-matter 样块。
  - 后续样块中的指派、depends_on、标题等不再被误认为调度元数据。
  - 正文内容仍从原始文本提取，额外样块仅作为正文保留，不静默改写任务内容。
  - 普通 `---` 分隔线没有已知字段，不触发重复块处理。
- `parse_task()` 检出额外样块时向 stderr 输出 `[hub] WARNING`，明确“字段已忽略，状态只取首块”，不中断扫描。
- 未改认领锁、DAG、适配器或 `run_once()`。

## 第 40 项自测

覆盖并断言：

| 场景 | 结果 |
|---|---|
| 单块 `status: done` | done，无 warning（回归） |
| 首块 done、次块 open | done，有 warning |
| 首块 open、次块 done | open，有 warning |
| 首块缺 status、次块 done | open，有 warning |
| 次块含 `depends_on: should-not-load` | 不参与依赖解析；原文仍保留在正文 |
| 正文普通成对 `---` 分隔线 | open，无 warning，正文不变 |

扫描层同时验证：首块 done 的任务跳过；首块 open、缺 status 和普通分隔线任务保留。

完整执行 `PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`：**40/40，rc=0**；旧 39 项全部通过。

## 真实事故与当前仓库复核

- 从 `c4ace1f` 读取历史 offline-e2e 双块任务：解析结果为首块 `open`，并产生额外 front-matter warning，符合“只认首块”的确定行为。
- 当前已由 WorkBuddy 合并为单块的 offline-e2e：解析为 `done`，无 warning。
- 当前 `tasks/` 全部任务逐一解析，额外 front-matter warning 数量为 **0**，未对正常任务误报。

证据输出：`/tmp/fm-duplicate-block-selftest.txt`、`/tmp/fm-duplicate-block-real-repo.txt`。

## 文档与范围

`docs/PLATFORM_GUIDE.md` 已补充：状态更新必须原地修改唯一 front-matter 块，禁止追加第二个 `---` 块，并记录 c4ace1f 真实事故。代码仅改 `hub.py`、`main.py`，其余为任务状态、结果、自评及看板刷新。
