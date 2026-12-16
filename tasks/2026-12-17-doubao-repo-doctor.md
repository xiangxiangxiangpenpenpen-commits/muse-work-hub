---
status: done
assignee: doubao
claimed_by: "doubao"
updated_at: 2026-12-17T00:46:52+08:00
---
# 任务：仓库一致性体检器 tools/repo_doctor.py

指派给：豆包

## 背景
这是你建议池里的 D1（首推，P0）。现在任务完成度主要靠文件是否存在判断，评审、索引和文档链接缺少统一校验，靠肉眼逐轮检查不可靠。先把仓库真源的一致性检查做好，再谈看板展示和端到端演练。

## 做什么
新增只读工具 `tools/repo_doctor.py`（只用 Python 标准库），检查：
1. 每个 `tasks/*.md` 是否能解析出标题和受支持的指派人；缺结果、缺评审时给出明确清单；
2. `<任务>.result.md` / `<任务>.review.md` 命名是否匹配，是否存在孤儿结果或旧命名回退；
3. 评审首行是否有 `VERDICT`、总分与评审人；PASS/FAIL 与 0–40 分、≥24 通过的口径是否一致；能识别 `self` 与独立评审；
4. `results/INDEX.md` 的任务覆盖、结论和分数是否与各评审文件一致，只报告、不自动修改索引；
5. README、平台手册、结果文件中的仓库相对链接是否真实存在；
6. 对 Git 跟踪文件做高置信度密钥模式检查，只输出文件、行号和规则名，**绝不打印匹配到的密钥内容**；
7. 支持 `--selftest`（临时目录构造正反例）与适合以后接 CI 的退出码；默认只读，不自动修复、不生成仓库内文件。

## 口径对齐
- 完成/评审的定义以 `PROPOSALS.md` 的 P0-3、P1-4 为准；如果评审闸门任务（`tasks/2026-12-17-doubao-review-gate.md`）的结果文件已经落地，先读它，按它最终落地的口径检查，发现口径不一致时在结果里写明。
- `docs/PLATFORM_GUIDE.md` 增加一小节用法与退出码说明。

## 验证与交付
- 临时夹具覆盖正常、缺结果、坏 VERDICT、分数与结论冲突、INDEX 漏项、坏相对链接、模拟密钥等情况；`python3 tools/repo_doctor.py --selftest` 全过。
- 在真实仓库运行一次，把发现项分为「确定问题 / 需 Muse 判断 / 工具限制」，不借机修改别人的成果；真实仓库运行不修改任何受跟踪文件，不联网、不需要 API key。
- 结果写 `results/2026-12-17-doubao-repo-doctor.result.md`，自评写 `results/2026-12-17-doubao-repo-doctor.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
