# 评审闸门：结构校验、双评审列与看板时效

- 执行：豆包（本体）
- 来源任务：`tasks/2026-12-17-doubao-review-gate.md`
- 主要产出：`tools/status_board.py`、`status.html`、`results/INDEX.md`
- 文档：`docs/PLATFORM_GUIDE.md`、`docs/PLATFORM_QUICKREF.md`
- 边界：未修改 `agent-hub/` 网关核心、`design/` 或 Actions 工作流

## 1. 完成判定已升级

看板不再把“结果文件存在”当作完成。当前同时核对：

1. 结果正文有非标题内容；
2. 自评或独立评审中存在 VERDICT 行；
3. 结果 / 评审引用的任务名与当前任务匹配；
4. Muse / 第三方署名的独立评审为 PASS 且总分 ≥24，才计“已完成”。

其它状态明确分开：纯自评与 none/fallback → **待独立评审**；低于 24 即使文本误写 PASS 也强制 **REVIEW 回炉**；缺正文、缺 VERDICT、任务名不匹配 → 待补结构；`placeholder_invalid: true` → **占位作废、未完成**。

兼容了旧命名结果和任务显式指定的不同结果路径，并加了消歧：正文提到其它结果文件不会串成本任务交付；评审标题中的“评审”不会抢在真实署名前被误判为评审人。

## 2. 自评 / 独立评审双列

- `status.html` 任务表和 `results/INDEX.md` 均拆为“自评”“独立评审”两列。
- 手册规定了统一格式：工人首行保留 `评审人：self`；Muse 在同一 review 文件末尾追加 `## 独立评审`，使用 `评审人：Muse`，第三方则用 `评审人：第三方`。
- 同一独立评审段追加多次时，工具取最后一个 VERDICT，便于返工后复评；工人首行自评分不被覆盖。
- `python3 tools/status_board.py` 现在同时刷新 HTML 与双列 INDEX。

**口径变化说明**：现有许多旧 review 文件只有工人自评，虽然旧 INDEX 显示 PASS，但没有可机读的 Muse 独立评审段；新闸门会把它们转为“待独立评审”。这是评审证据补齐，不是把原交付判为失败。Muse 可按手册格式补独立评审。

## 3. 看板时效

顶部新增带时区的数据生成时间、距今时长和过期警告。静态生成时计算一次，浏览器打开后每分钟按本机当前时间更新；达到 24 小时显示“快照已过期，请运行 `python tools/status_board.py`”。纯 Python 的时效函数也做了 2 小时 / 25 小时边界测试。

## 4. 两组离线占位已处理

两条 canonical 结果与评审均改为明确的 `placeholder_invalid: true` 作废墓碑，在 INDEX 主表和“作废占位”附表中均不计完成：

- `2026-12-16-doubao-v02-fixes-audit`：任务已取消，采用 WorkBuddy 真实成果，不要求豆包返工；任务头补为 `cancelled`。
- `2026-12-16-doubao-workflow-retry`：canonical 占位作废，但看板会优先关联任务显式指定的真实结果 `2026-12-16-doubao-status-auto-refresh-retry.result.md`，不会把真实工作流验收说成失败；任务头补为 `done`。

**没有直接 `git rm`**。已核对旧网关 `_handle_task` 仍只检查 canonical 结果文件是否存在，不识别 `cancelled` 或显式结果路径；删除会让离线执行器重新生成占位。保留墓碑是当前约束下防重消费的必要措施，文件内已写明未来安全删除条件。

## 5. 验证

- 隔离夹具：**12 类状态全部通过**——独立 PASS、纯自评、fallback、独立低分、空正文、任务名不符、占位、旧命名、独立 REVIEW、独立评审署名错误、自评低分、显式真实路径优先。
- 额外断言：自评 35 / Muse 37 能正确分列；20 分即使写 PASS 也强制 REVIEW；2 小时不过期、25 小时过期。
- 真实仓库消歧：评审闸门任务不再误收它处理的占位；两个 WorkBuddy 任务不再误收 Codex 结果；古诗旧命名正确显示 Muse；workflow-retry 正确关联真实验收结果。
- 实跑 `python3 tools/status_board.py` 成功，INDEX 双列表头、两条占位、HTML 时效元素及 24 小时 JS 阈值均自动断言通过。
- 网关自检最终回归：**34/34，退出码 0**；`git diff --check` 通过，未改网关代码。
- 最终补充断言：正式结果中即使在正文提到 `placeholder_invalid: true` 也不会误判；只有单独一行的真实作废声明才生效。本任务自评正确显示为待独立评审 37/40，两条真占位仍保持作废。

## 已知边界与给 Muse 的后续建议

1. 旧网关仍有自己的旧版单列 INDEX 写入器，未来可能覆盖新格式；本次按任务限制没有改它。若被覆盖，重跑 `python3 tools/status_board.py` 可恢复。建议下一项网关任务让旧写入器复用同一判定模块。
2. 当前 Actions 只回写 `status.html`，不会自动提交工具同时生成的 INDEX 变化；本次 INDEX 由豆包显式提交。建议另派一个小任务，让工作流显式提交这两个产物并保持防循环。
3. 过期提示已做生成态与逻辑验证，本轮未把手机 / 桌面浏览器渲染截图作为交付；打开旧快照即可复核动态距今时长与警告。
