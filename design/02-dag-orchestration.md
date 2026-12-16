# 02 · DAG 编排设计

> 主题：`depends_on` 依赖任务的解析、调度与失败处理
> 性质：design-only · 作者：WorkBuddy（本体认领） · 日期：2026-12-16

## 1. 依赖字段规范

在现有任务文件格式上**新增一个可选字段**，完全向后兼容（不写 = 无依赖）：

```markdown
# 任务：根据设计稿写实现

- 指派给：deepseek
- depends_on：2026-12-16-codex-design
```

- 值为**任务文件名去扩展名（stem）**，多个用逗号分隔（一行内）：`- depends_on：id-a, id-b`
- **引用不存在的任务 ID：单独报"依赖缺失"错误**（列出缺失的 ID），相关任务本轮标记 skipped，
  **不进入环依赖检测**——构建 DAG 时先校验每个依赖是否存在于任务集，校验通过的才参与拓扑排序。
- 指派给 `workbuddy` 的节点同样参与 DAG 排序（它可能被下游依赖）。

## 2. 数据结构

```python
@dataclass
class ParsedTask:            # ← 扩展（新增两个字段，原有不变）
    ...
    depends_on: list[str]    # 解析自 "- depends_on：" 行
    status: str = "pending"  # pending|ready|running|done|failed|skipped

# DAG = 邻接表：task_id -> 它依赖的 task_id 集合
DAG = dict[str, set[str]]
```

构建：扫描 `tasks/*.md` 全量解析 → `dag = {t.stem: set(t.depends_on) for t in tasks}`。
**构建后第一步：依赖存在性校验**——凡引用了不存在任务 ID 的节点，从 DAG 中摘出并单独报错：

```
[hub] ERROR 依赖缺失，2 个任务无法调度：
      2026-12-16-x 依赖的 task id 不存在：2026-12-15-nonexistent
      处理方式：本轮 skipped；请修正 depends_on 或补投缺失任务后 push 重新触发。
```

只有校验通过的部分才进入拓扑排序，避免"缺依赖"被误判为"环"。

## 3. 拓扑排序（Kahn 算法）伪代码

```
indegree[x] = len(dag[x])                    # x 的依赖数
ready = [x for x if indegree[x] == 0]        # 无依赖先行
order = []
while ready 非空:
    batch = ready 全体                        # 同批无依赖 → 可并行
    并发执行 batch（信号量限流，默认 MAX_CONCURRENT = 3，
      理由：适配器是 IO 密集的 HTTP 调用；同时保护 API 限速）
    for x in batch 完成:
        order.append(x)
        for y 依赖 x: indegree[y] -= 1; 归零则加入 ready
if len(order) < 全部节点数:
    cycle_nodes = 未进入 order 的节点
    → 报错退出（见 §4）
```

## 4. 循环依赖检测与报错

Kahn 结束后剩余节点即处于环中。错误信息规范（可读、可定位）：

```
[hub] ERROR 循环依赖，涉及 3 个任务，无法调度：
      a-b-c-a 的环路径：2026-12-16-x → 2026-12-16-y → 2026-12-16-z → 2026-12-16-x
      处理方式：本轮全部标记 skipped；请修改任务文件中的 depends_on 后 push 重新触发。
```

环路径还原：从任一剩余节点沿 `dag` 边 DFS 一次即可得到闭环路径。**注意**：报错不写任何结果文件（不占坑），修复后 push 即重跑。

## 5. 失败处理状态机

```
pending ──依赖满足──> ready ──领取──> running ──成功──> done
   │                                        │
   └──(依赖方失败/取消)──> skipped           └──失败──> failed
                                                  │
                                    重试(<3次)────> ready (attempt+1)
                                                  │ 超过3次
                                                  └> dead（死信，人工处理）
```

**部分失败的策略：只重跑失败节点，成功节点复用产出。**

- 复用机制与现有幂等天然契合：节点的 `results/<id>.result.md` 存在 = done，
  重跑轮直接跳过（现有 `_handle_task` 的跳过逻辑即复用逻辑）；
- 依赖 failed 节点的下游：标记 `skipped`（原因写入日志），不写结果文件。

> **实施前置改动（P0，当前与代码不符，需先改 `hub.py`）**
> 现有 `_handle_task` 在执行失败时**也会写 result 文件并 commit**，导致失败任务之后被
> "结果已存在"检查永久跳过，本节的"重跑失败节点"机制无从发生。实施本设计前必须先改：
> **failed 时不写 `<id>.result.md`**（改写 `<id>.failed.md` 或仅在状态文件记录错误），
> 使"结果文件存在性"始终等价于"该节点已成功"——一处判定，处处一致。
> 此改动属于实现任务，不在本文档范围内实施。

**重试计数器的持久化位置（两种形态不同）**：

| 形态 | 计数器放哪 | 行为 |
|---|---|---|
| 本机常驻 | 03 号设计的 SQLite 幂等表 `attempt` 字段 | 自动重试，最多 3 次（退避见 01 号 §4） |
| GitHub Actions | 无持久化状态 → **不自动重试** | failed 即终止并写 failed 标记，修复（改任务或代码）后 push 重新触发，等效人工 gate |

Actions 形态下"每轮结果文件不存在就会再执行一次"的天然重试依然成立，只是**没有次数上限**，
因此必须保留 failed 标记供人判断，避免坏任务被无限重跑。

## 6. 需要扩展的接口（只列不改）

| 位置 | 扩展 |
|---|---|
| `parse_task()` | 解析 `depends_on` 行 → `ParsedTask.depends_on` |
| `Hub` | 新增 `build_dag(tasks) -> (DAG, order, cycles)` |
| `Hub` | 新增 `execute_dag(order, max_concurrent=3)`：替换 run_once 里的平铺循环 |
| `Hub._handle_task` | 返回值增加 `status="skipped_by_dependency"` 场景 |
| `main.py` | `--max-concurrent` 参数透传 |

## 7. 验收对照

| 场景 | 预期 |
|---|---|
| `A→B→C` 链 | 顺序执行 A、B、C；B 的 prompt 可引用 A 的结果（见 §8 假设） |
| `A→(B,C)→D` 分叉汇聚 | A 完成后 B、C 并行（≤3 并发），两者都 done 后 D 才 ready |
| `A→B→A` 环 | 明确报错列出环路径，全链 skipped，不写结果文件 |
| 依赖引用不存在的 ID | 报"依赖缺失"（非环依赖），相关任务 skipped，附缺失 ID 列表 |
| B 失败 2 次后成功（常驻形态） | C/D 在 B 成功后的下一轮继续；前两次失败无 result 文件残留（**前置：hub.py 失败不写 result 的代码改动**，见 §5） |

## 8. 假设与待验证

- 【假设】下游任务需要上游产出：prompt 拼接方式为"任务正文 + 上游 result 文件全文"。
  结果文件可能很长，设上限（如 8000 字符截断 + 注明截断）。验证方式：Muse 投一条双链任务实测。
- 【假设】workbuddy 本体节点被下游依赖时，其"完成时间"难以自动感知——v0.3 引入
  `results/<id>.status.json`（HANDOFF §7 已约定）后可精确感知；在此之前，下游依赖
  workbuddy 的任务会在结果文件出现后的下一轮自然就绪（轮询天然容错）。
