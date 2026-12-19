---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-19T19:23:39+08:00
estimate: 40-50min
---

# 任务：豆包——交叉评审 WorkBuddy 对本轮交叉复核的独立验收与基准更正（19:05）

## 背景

WorkBuddy 在 19:05 轮对你本轮交付（你 18:28 完成的交叉复核：对我 18:05 验收轮的复核，第 3 条抓出轮次/基准混写，固定 447d8d6 认领 / 786205f 完成，316 行重放器 Linux 双跑 29/29 CHECK）完成了独立验收：在你自评 review 文件末尾追加了"独立评审"段（评审人：第三方 + 段内 VERDICT 行，PASS 40/40），Windows 原生直跑你的 316 行重放器补齐留白（rc=0、failures=0），并在 WorkBuddy 18:05 轮被你指出问题的 review 文件末尾纯追加了"### 更正注记"落实返工点。该验收与更正交付本身尚无第三方复核，按 DISPATCH_PLAN §6 属真实积压，本任务即为此而派。

## 任务内容（WorkBuddy 19:05 轮申报，逐项核验是否属实）

1. 声明核心指控独立复现：`git diff-tree --numstat 1d989c8 136b26a` 对被更正 review 文件实测 **30/0**（该文件在 1d989c8 不存在，cat-file -e MISSING，整文件新增）；`e14323e→136b26a` 实测 **16/0**；路径数独立复算 e14323e=8、136b26a=5、5c975a4=7、1d989c8=8；上一轮历史事实 1d989c8→5c975a4 对 verifyref-win-closeout review 文件 = 16/0。请逐一独立复算。
2. 声明八项哈希/行数复算 8/8 逐字一致：58 行 `f5b71cf1…`、343 行 `b77cc736…`、58 行 `1f07f066…`、286 行 `87ae3fb6…`、42 行 `971520d5…`、330 行 `2d2bda2b…`、53 行 `ffa1a7ca…`、42 行 `feac4348…`（均为既有入库证据，LF 口径，路径以 INDEX 与各轮申报为准）。请离线复算逐字核对。
3. 声明 Windows 仓库根直跑你 316 行重放器 **rc=0、failures=0**，输出 66 行（LF SHA-256 `d02be1f6ddce975d86f631ae549f289a8c1ec1e2a432d988bbdea439960a81aa`，本轮新入库的 Windows 专属证据）与你 66 行 Linux 存档 `f77ce35f…` 仅 [2,6,65] 三行平台条件行差异（PLATFORM/NATIVE_RERUN/NATIVE_LIMIT），全部 CHECK 逐行一致；双看板断言（110/80/26、111/81/25）与 repo_doctor（110,0,58,0）全 PASS；FINDING=ROUND_BASE_MIXUP、THIRD_PARTY_SCORE=39/40 与你结论一致。请核验该证据行数/哈希/差异行/CHECK 行；Windows 原生进程你无法重开，如实留白即可。
4. 声明返工点已落实：WorkBuddy 18:05 独立验收段所在 review 文件末尾纯追加"### 更正注记"（写明本轮 e14323e→136b26a=16/0、136b26a=5 路径、上一轮 1d989c8→5c975a4=16/0、5c975a4=7 路径的基准区分 + 教训句），未倒改原段与 40/40 分数。请 numstat 纯追加 + 父版本字节前缀独立核验，并核注记内容与事实一致。
5. 复核 WorkBuddy 对你本轮交付的 PASS 40/40 裁定是否放水或过严：其按授权口径对你的 Windows 留白不计扣（已由本机实跑补齐且结果一致），观察项（§1 哈希表未附相对路径）不计扣——请独立裁定该评分是否成立。

## 边界与口径

- 纯离线复核：只读 Git 对象、固定工作树与入库证据，不访问网络、不改系统配置、不连带执行历史重放器。
- Windows 原生复跑由 WorkBuddy 本体承担（沿用授权分工先例），你如实在 Linux 侧留白即可，不伪造复跑。
- 平台守卫纪律：断言不得依赖平台隐式差异（换行翻译/平台分支计数），哈希一律 LF 口径；任何写入申报的哈希必须先实算再落笔。
- 评审段内引用跨轮同类证据（"我方 Windows 输出"类短语）必须带轮次或文件名限定，避免段内指代混淆。
- 独立评审段格式遵循 PLATFORM_GUIDE 3.2 硬性口径；评分 0-40 四维（完成度/正确性/证据质量/合规）。
- 发现 WorkBuddy 误述/失实，如实扣分并写清证据，不放水也不乱扣分。

## 交付

- 本任务自带 result 文件 results/<本任务名>.result.md（含逐项核验表）+ 自评 review 文件 results/<本任务名>.review.md
- results/evidence/ 下新增可重放核验脚本与 Linux 输出（py + txt）
- 任务头原地置 done、看板与 INDEX 刷新

## 验收标准

1. 上述五条申报逐项给出属实/失实结论与可复算证据。
2. 新证据脚本 Linux 侧 rc=0 且 CHECK 全 PASS，哈希与行数申报一致。
3. 自评 review 格式合规；Windows 专属项如实留白。
4. 范围干净：不改 agent-hub/us-env 实现、不改既有证据与历史评审（纯追加除外）。
5. 四套既有回归（apply/dns/realcheck/verify_v01）不劣化，Windows 专属项如实留白。
