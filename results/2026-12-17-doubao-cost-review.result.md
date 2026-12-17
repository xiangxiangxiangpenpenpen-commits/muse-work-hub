# 结果：N7 成本看板交叉评审 + dispatch 残留导入清理

- 执行：doubao（云主机 Linux）
- 完成时间：2026-12-17T08:26:26+08:00
- 评审对象：`2026-12-16-workbuddy-cost-dashboard`
- 范围遵守：仅删除两处 dispatch 未使用导入、追加 N7 独立评审及本任务交付；未改 `agent-hub/` 实现、未改 `design/`、未申请或填写 API key。

## 1. N7 独立评审结论

已在 `results/2026-12-16-workbuddy-cost-dashboard.review.md` 末尾追加合规 `## 独立评审` 段：**第三方独立 PASS，32/40**。原 WorkBuddy 自评完整保留。

原任务验收逐项核对：

| 验收项 | 独立结论 |
|---|---|
| 用量计数、统一记账、API/offline/失败语义 | 主体通过；usage=None/{} 可容错，正常 usage 计费正确；畸形 usage 有缺陷 |
| 自然月汇总、跨月切分 | 通过；11 月、12 月、次年 1 月次数/token/费用互不混算 |
| 2786 阈值、80% 预警、warn/block | 数值边界通过；block 对免费 offline 有误阻断缺陷 |
| BaseAdapter、cost_alert、--status 接线 | 主链路通过；status 成本段 rc=0，审计白名单有效 |
| 单价走配置、不写 key | 通过；通用与适配器覆盖、limit/action 环境配置均生效 |
| 自测与补边界用例 | 当前完整自测 42/42；新增独立边界发现 3 个未覆盖问题 |

独立评审提出三项返工点，未越权直接修改 WorkBuddy 代码：

1. `adapters.py` 的 token `int()` 转换在 API 异常保护范围外，非数字 usage 会抛出 ValueError，且账本不记成功或失败。
2. 阈值检查位于 offline 分支之前，block 达线后免费离线执行也返回 blocked。
3. `cost.py` 未校验 JSONL 每行是对象，合法 JSON `[]` 会使 `month_summary()` 抛 AttributeError。

## 2. 完整自测与状态实测

命令：

```bash
cd agent-hub
PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest
python -m agenthub.main --status
```

结果：

- 完整自测 **42/42，rc=0**，输出保存于 `/tmp/cost-review-selftest.txt`。
- `--status` **rc=0**，成本段包含月份、API/失败/离线次数、token、费用、本体执行次数、2786 告警线、剩余额度、超额动作和单价，输出保存于 `/tmp/cost-review-status.txt`。
- 当时状态读数为 API 0、离线 232、失败 0、WorkBuddy 本体 2、本月 token 0、费用 0、剩余 2786；这些是运行时数据快照，不作为固定验收值。
- `git check-ignore -v agent-hub/data/cost.jsonl` 命中 `agent-hub/.gitignore:23:data/`，账本未入库。

## 3. 六组独立边界实测

命令：

```bash
cd agent-hub
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 python3 /tmp/cost_review_boundaries.py
```

脚本 `/tmp/cost_review_boundaries.py`，完整输出 `/tmp/cost-review-boundaries.txt`，测试替身不联网、不使用真实密钥，全部数据位于临时目录。测试程序完成 6 组并正常退出，发现项通过显式异常捕获记录，不把“发现问题”误算为测试脚本失败。

| 组别 | 实测结果 |
|---|---|
| G1 空文件/坏行/非对象 JSON | 不存在文件、空文件、空行与非法 JSON 行通过；`[]` 触发 AttributeError |
| G2 跨月切分 | 11 月 1000 token/¥0.002、12 月 2000/¥0.004、次年 1 月 3000/¥0.006，各自独立 |
| G3 阈值与审计 | 7/10 无告警，8/10 预警且 remaining=2，10/10 warn 放行，block 拦截；cost_alert 共 3 条，默认线 2786 |
| G4 usage 与统一记账 | None/{} 均按 0 token；100+50 token 得 ¥0.0003；非数字 token 抛 ValueError，账本 3→3 |
| G5 block 实际接线 | API 在 `_call_api` 前阻断，替身网络调用 0 次；offline 同场景被误阻断 |
| G6 配置与审计白名单 | 单价/limit/action 配置生效；token、prompt 字段被丢弃并记录 redacted，敏感值未落盘 |

## 4. dispatch 残留导入清理

- `tools/dispatch.py`：仅从 `dispatch_server` 导入列表删除未使用的 `CST`。
- `tools/dispatch_e2e.py`：同样仅删除未使用的 `CST`。
- 在由当前 HEAD 本地 clone、应用这两处补丁并移除 origin 的临时副本复跑，避免真实仓库自动追加证据：

```text
=== dispatch-client 自检通过 7/7 ===
=== dispatch-e2e OK（12/12 步，全程无 push）===
```

- 两次均为 rc=0，输出分别在 `/tmp/cost-review-dispatch-client.txt`、`/tmp/cost-review-dispatch-e2e.txt`。
- 临时副本 `git diff --exit-code -- results/evidence` 通过，状态仅有两处授权 import 修改；真实仓库证据文件未被测试改写。
- 按任务说明未额外运行 `tools/e2e_drill.py`。

## 5. 看板与限制

- 评审后运行 `python3 tools/status_board.py`，实际生成物按当前工具为 `status.html` 与 `results/INDEX.md`；仓库及工具没有 `status.md` 输出。
- N7 的独立评审签名使用枚举 `评审人：第三方`，分数与 PASS 均可被看板识别。
- 刷新后看板快照为 45 个任务、独立评审完成 15、待独立评审 27；`results/INDEX.md` 中 N7 已变为“已完成 · 第三方 PASS 32/40”，本任务按规则显示“待独立评审 · self PASS 39/40”。
- 本任务只做交叉评审与两处导入清理，N7 的三项代码缺陷留给后续返工任务处理。
