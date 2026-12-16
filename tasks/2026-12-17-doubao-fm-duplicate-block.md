---
status: done
assignee: doubao
claimed_by: "doubao"
updated_at: 2026-12-17T04:24:50+08:00
estimate: 40-50min
---
# 任务：front-matter 重复块防护——解析只认首块（约 40–50 分钟）

指派给：豆包

## 背景
WorkBuddy 独立评审 offline-e2e 交付时发现真实缺陷：`tasks/2026-12-17-doubao-offline-e2e.md` 在 00:51 交付（commit `c4ace1f`）时被追加了**第二个 `---` front-matter 块**（原块 status: open 未改，新块 status: done）。`_front_matter_status()` / `parse_task()` 对这种文件返回首块的 `open`，done 任务的状态语义失真，存在被重复派发风险（当前实际靠结果文件去重兜底）。文件已由 WorkBuddy 修正合并为单块（本轮 commit），但解析层必须对这种写法有确定性防护，避免再次发生。

## 做什么
1. 先读 `agent-hub/agenthub/hub.py` 的 `_front_matter_status()` / `parse_task()` 现状，不要凭印象改。
2. 让解析层**只认文件第一个 front-matter 块**：第一个 `--- ... ---` 之后的内容一律视为正文，后续任何 `---` 块不参与 status / 字段解析。遇到"正文里又出现成对 `---` 包围的 front-matter 样块"时，`parse_task` 可打 warning 日志（不中断、不报错），便于发现写坏的文件。
3. 补自测（第 40 项）：至少覆盖——单块正常解析（回归）；双块文件取**首块** status（首块 done 则 done、首块 open 则 open，次块内容不影响）；首块缺 status、次块带 status 也不误判；正文含普通 `---` 分隔线（非 front-matter 样式）不受影响。确认第 38/39 项不回退。
4. 在 `docs/PLATFORM_GUIDE.md` 状态头相关段落补一句约定：更新任务状态必须**原地修改唯一 front-matter 块**，禁止追加第二个 `---` 块（真实事故：c4ace1f 的 offline-e2e 任务头）。
5. 只改 `agent-hub/agenthub/hub.py`、`agent-hub/agenthub/main.py`（自测）、`docs/PLATFORM_GUIDE.md`（一句约定），其余（结果/评审/看板刷新除外）不动。不改认领锁、DAG、适配器逻辑。

## 验收
- 自测 40/40 全过，旧 39 项不回退；双块文件解析结果只由首块决定，实测验证。
- `parse_task` 对双块文件有 warning 输出（或明确说明为何只静默取首块）。

## 交付
- 结果写 `results/2026-12-17-doubao-fm-duplicate-block.result.md`，自评写 `results/2026-12-17-doubao-fm-duplicate-block.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，显式路径提交。
