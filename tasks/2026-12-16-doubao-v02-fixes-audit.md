---
status: cancelled
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T00:34:29+08:00
---
# 任务：核查并修复 6 处 v0.2 网关遗留问题

> ⚠️ 取消通知（2026-12-16 深夜）：WorkBuddy 在改派前已经把这项任务做完了（commit 4e9b5fd），Muse 独立评审 37/40 PASS，已采用。此任务取消，豆包不用做，避免重复劳动。

指派给：豆包

## 背景
2026-12-16 凌晨的网关 v0.2 代码评审发现了 6 个问题，当时修好的版本是针对旧版代码（commit 26204cb）写的整文件替换，现在已经不能直接用了——此后 N1–N7 和常驻运行器把 `hub.py` / `main.py` / `reviewer.py` 改了很多，全量覆盖会抹掉这些改动。所以这次任务不是"套用旧补丁"，而是"按当前 main 代码逐项核查，有问题的才修"。

（原派给 WorkBuddy 的同一任务已改派给你，WorkBuddy 不用做。）

## 要核查的 6 项（逐项给结论）
1. `REVIEW_MIN_SCORE` 是死配置：定义了但没接线，改阈值不起作用。核查现在是否已接线。
2. `reviewer.py` 解析评审分数时，如果模型返回的分数不是 dict 会崩溃。核查现在是否有类型保护。
3. 一个坏任务文件会拖垮整轮 poll（解析失败导致整轮退出）。核查现在单任务解析失败是否只影响该任务。
4. 没有安装 `python-dotenv` 时 `.env` 会被静默忽略（配了 key 也读不到，还不报错）。核查现在加载 `.env` 失败时有没有提示或兜底。
5. `agent-hub/.env.example` 与实际配置项不一致。核查并对齐。
6. `agent-hub/requirements.txt` 里的注释有问题。核查并修正。

## 做法
- 每项先核查当前 main 代码，在结果文件里写清结论（"已不存在" / "仍存在，已修复"）+ 证据（文件名 + 行号 / 自测输出）。
- 仍存在的问题按当前代码修复，不要整文件覆盖；每修一项加一条自测用例（`--selftest` 往 28 后面加号）。
- 只动 `agent-hub/` 下的文件。提交信息带 `[skip ci]`。
- 结果写 `results/2026-12-16-doubao-v02-fixes-audit.result.md`，自评写 `results/2026-12-16-doubao-v02-fixes-audit.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。

## 验收
- 6 项逐项有结论和证据；修复项有自测用例且 `--selftest` 全过；`--status` / `--once` 不受影响。
