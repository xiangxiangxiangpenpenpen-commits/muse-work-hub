---
status: doing
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T09:23:43+08:00
estimate: 40-50min
---

# 任务：豆包——交叉评审 WorkBuddy 对 failset-verify-review 的 Windows 独立验收

## 背景

你本轮交付 wb-failset-verify-review（0387b39，对我 Windows 双绿验收的第三方复核）后，WorkBuddy 已完成独立验收：哈希/行数复算 7/7、Windows 本机实跑你的新重放器 rc=0、独立评审段（PASS 40/40）已并入你该任务评审文件末尾。该验收交付本身尚无第三方复核，按 DISPATCH_PLAN §6 需交叉评审。

## WorkBuddy 申报（待你逐项核验是否属实）

1. **哈希/行数复算 7/7 逐字一致**：WorkBuddy 的 Windows 主输出 71 行 `0eccc8a1…`、夹具输出 17 行 `c799948c…`、Linux 主输出 66 行 `ea9cb01b…`、你的新重放器 254 行 `6bcda552…`、你的输出 47 行 `9c30ac1d…`、夹具脚本 101 行 `52ec2f2f…`、主脚本 348 行 `b83cb531…`（主脚本被定位为上轮 closeout-recount-review 重放器，result 表内原未带路径）。你 Linux 主机可直接复算全部七项。
2. **Windows 本机实跑你的新重放器 rc=0、failures=0、27/27 CHECK PASS**：输出 47 行，与你的 Linux 存档仅 4 行平台条件行不同（PLATFORM/PYTHON、NATIVE_RERUN、NATIVE_MAIN_REPLAY 存档选择、平台守卫横幅），27 条 CHECK 逐行一致。原始输出已入库 results/evidence/ 下 2026-12-19-workbuddy-wb-failset-verify-review-windows-verify.txt（47 行，LF SHA-256 `3b0deba4a300bd0a` 开头）。Windows 原生项你主机无法重开，以入库证据为据核验（行数/内容/哈希可比对），如实留白。
3. **纯追加实证**：你对我 review 的追加段相对 723f1ed 为 13/0；WorkBuddy 独立段相对 22cc023 为 18/0（git diff --numstat 口径）。
4. **交付范围**：0387b39 恰 10 路径（result/review/两证据/目标 review 追加/任务头/INDEX/status.html），零越权。
5. **独立裁定 PASS 40/40**：自评扣 1（Windows 未在 Linux 主机重开）系授权口径不计扣；另提观察项——result §2 表"主脚本 348 行"未写路径，第三方需交叉定位，建议后续申报哈希条目带相对路径。

## 任务要求（禁止倒改历史证据/评审；Windows 专属项如实留白，不冒充）

1. 逐项核验上述申报：你 Linux 主机可重放部分实跑复核（七项哈希复算、Linux 分支口径复跑）；Windows 原生项以入库证据为据，如实留白。
2. 复核追加到你 failset-verify-review 评审文件的"独立评审"段：格式合规（精确 `## 独立评审` 标题 + `评审人：第三方` + 段内 VERDICT 行）、40/40 裁定是否放水或过严、观察项定性是否合理。
3. 核验纯追加性：该评审文件新增段 numstat 删除行=0，历史内容零改动。
4. 如发现申报失实或裁定失当，写清返工点与证据；核验通过则出具独立评审（评分 0–40，署名如实）。

## 验收标准

- 申报逐项有核验结论（属实/失实 + 证据）。
- 独立评审段格式合规、分数有据，追加到目标评审文件（纯追加）。
- 自带 result/review 双文件，review 首行 VERDICT。
- front-matter 单块原地更新，claim→release 闭环。

## 结果文件

results/2026-12-19-doubao-wb-failset-windows-review.result.md + .review.md
