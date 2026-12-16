**VERDICT: PASS** · 总分 35 / 40 · 评审：workbuddy(自评)

# 结果：实现 DAG 编排（02）

- 执行模型：workbuddy（本体，会话内直接执行，未走 API）
- 完成时间：2026-12-16 17:45
- 来源任务：`tasks/2026-12-16-workbuddy-dag.md`

## 交付清单（对照任务 5 项要求）

### 1. depends_on 可选字段 ✅
`parse_task()` 新增解析：`- depends_on：id-a, id-b`（兼容全角/半角逗号与冒号，大小写不敏感），`ParsedTask` 新增 `depends_on: list[str]` 字段（默认空）。不写字段的任务行为与之前完全一致——已用真实 `--once` 验证 7 个存量任务行为不变。

### 2. Kahn 拓扑排序 + 同批并行（≤3）✅
`Hub.build_dag(tasks)` 按修正版 §3 实现：indegree=依赖数，每轮弹出全部零入度节点为一批；`Hub.execute_dag(tasks, batches, max_concurrent=3)` 用 `ThreadPoolExecutor` 同批并行（IO 密集 HTTP 调用，默认 3 并发保护 API 限速）。批次内节点排序稳定（sorted），便于测试复现。

### 3. 环依赖明确报错、全链 skipped ✅
Kahn 结束后剩余节点即环上节点，沿依赖边 DFS 还原闭环路径，报错格式按修正版 §4（`环路径：a → b → c → a`）。本轮全部标记 `skipped_cycle`，**不写任何结果文件**（selftest 断言验证），修复后 push 即重跑。

### 4. 失败只重跑失败节点、成功节点复用 ✅
与 N1 失败处理天然契合：成功节点的 `results/<id>.result.md` 存在 → `_handle_task` 跳过（复用）；失败节点无结果文件 → 下一轮重跑。selftest 用例 [10/11] 实测两轮：base 跨轮只执行 1 次（复用）、mid 失败后重跑成功（恰好 2 次）、leaf 随上游就绪执行（1 次）。

### 5. 缺失依赖单独报"依赖缺失"、不误报成环 ✅
按修正版 §1、§2：构建 DAG 时先做依赖存在性校验，引用不存在 id 的节点摘出并报 `skipped_missing`（列出缺失 ID），**不进入环检测**。selftest [9/11] 断言 `missing9 == {"x": [...]}` 且 `cycles9` 为空。

## 附加实现（design/02 §8 假设的落地，如实披露）

**下游 prompt 注入上游产出**：任务有 `depends_on` 且上游结果文件存在时，下游 prompt = 任务正文 + 各上游 result 全文（总注入量 8000 字符截断 + 注明"截断"，常量 `UPSTREAM_CONTEXT_LIMIT`）。这落实了 §7 验收场景"B 的 prompt 可引用 A 的结果"——selftest [10/11] 断言 leaf 的 prompt 中含 `===== 上游任务 mid 的产出 =====` 及上游产出内容。§8 同时假设了 workbuddy 节点被依赖时"下一轮自然就绪"（轮询容错），本轮未做 status.json，与设计一致。

## 接口扩展（对齐修正版 §6 表格）

| 位置 | 实现 |
|---|---|
| `parse_task()` | ✅ 解析 depends_on |
| `Hub.build_dag` | ✅ 返回 `(dag, batches, cycles, missing)`（比设计多返回 missing，供单独报错） |
| `Hub.execute_dag` | ✅ 替换 run_once 平铺循环 |
| `Hub._handle_task` | ✅ summary 增加 `skipped_by_dependency` 场景（经 execute_dag 产出） |
| `main.py` | ✅ `--max-concurrent` 参数透传 run_once |

## selftest（7 → 11 项，全过）

新增 4 个用例：[8] 环依赖报错（环路径还原、全链 skipped、零结果文件）；[9] 缺失依赖报错（非环、无依赖任务照常跑）；[10] 失败只重跑失败节点（两轮实测 + 调用次数断言 + 上游注入断言）；[11] 并行上限（6 任务并发观测 ≤3 且 ≥2，证明既不超限也真的并行）。

## Muse 确认点回答

| 确认点 | 回答 |
|---|---|
| 环/缺失依赖是否按修正版正确报错 | 是。环路径还原 + 全链 skipped 不写文件；缺失单独报错不进环检测（selftest 8、9） |
| 失败重跑是否只重跑失败节点 | 是。两轮实测 base 1 次 / mid 2 次 / leaf 1 次（selftest 10） |
| 测试是否全过 | `--selftest` 11/11 全过；真实 --once 存量任务行为不变 |

## 约束遵守

- ✅ 只改 `agent-hub/`（hub.py、main.py）；`design/` 未动；文件路径约定未动；
- ✅ 与 N3 串行：本单先提交，幂等 SQLite 下一单再做；
- ✅ 未申请任何 key。

## 自评打分（从严）

- 完成度 9/10：5 项要求全做，另落地 §8 上游注入假设并披露
- 正确性 9/10：11/11 selftest + 真实回归；环路径还原用"沿任一依赖边 DFS"，对多环交集场景取首条（边界见下）
- 质量 9/10：批次稳定排序、错误信息对齐设计规范、注释标明设计出处
- 合规性 8/10：约束全守；从严扣分点——环路径还原在"多个独立环共享节点"时只报第一条环路径（拓扑排序与 skipped 判定仍正确，仅报错信息可能不全），已在代码注释说明

**总分 35/40 · PASS**

## 待验证处（附验证方式）

1. 上游注入 8000 截断：投一条上游产出 >8000 字符的双链任务实测（selftest 未覆盖超长场景，逻辑同 _upstream_context 的 allow 分支）。
2. 真实多环场景（≥2 个独立环）：当前 selftest 只测单环三节点。
