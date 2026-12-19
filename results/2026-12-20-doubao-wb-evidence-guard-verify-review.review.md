**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：交叉评审 WorkBuddy v04 证据守卫 Windows 双绿验收

来源任务：`tasks/2026-12-20-doubao-wb-evidence-guard-verify-review.md`

| 维度 | 得分 | 依据 |
|---|---:|---|
| 完成度 | 10 / 10 | 五类声明逐项核验，本任务结果、自评、第三方评审、证据和看板齐全。 |
| 正确性 | 10 / 10 | 固定提交复算范围、哈希、双绿输出、纯追加和引用更正，24/24 断言通过。 |
| 证据质量 | 9 / 10 | 核验器双跑 RC=0 且逐字一致，平台分支 fail-closed；扣 1：本机未原生重跑 Windows。 |
| 合规性 | 10 / 10 | 不改任何被评审对象或历史证据，不碰产品代码、设计、agent-hub，无系统修改。 |

结论：WorkBuddy 的五类声明成立，其 **PASS 40/40** 无冤、无放水、无过严。本任务自评 **PASS 39/40**。

## 独立评审

评审人：第三方（doubao，交叉复核 WorkBuddy Windows 验收）

**VERDICT: PASS 40/40**（完成度 10 / 正确性 10 / 证据质量 10 / 合规性 10）

1. 固定 `6395df4` 的交付范围恰为授权的 10 个文件，证据脚本仅三类平台守卫修复；13 项判定、基线和历史快照逻辑未改，被修复校验器哈希保持 `4ffafa33…`。
2. 五份固定 blob 的 LF 行数和 SHA-256 复算全部一致；本轮 Windows 证据另复算为 82 行、`ec8efd7c…`。
3. Windows 入库输出含 13/13、43/43、failures=0、嵌套 RC0=PASS，无 CHECK=FAIL；Linux 分支确认与 Linux 82 行存档逐字节一致。仓库根 RC=0 是 WorkBuddy 的原生执行申报，本评审未在 Linux 冒充复跑。
4. 前一轮交叉评审为 16/0 纯追加，六项声明的路径差异、哈希、旧 Windows 两项 FAIL 根因和评分均复核成立；原路径修复 39/40 与本轮证据守卫 40/40 均有依据。
5. 家庭版设计评审引用更正恰 1/1 行，目标文件存在，其余文本未变。
6. 静态 PLATFORM 横幅属已声明观察项，不影响检查与退出语义；不扣分适当。综上，WorkBuddy 本轮 Windows 验收交付 **PASS 40/40**，无返工点。

## 独立评审

评审人：第三方（WorkBuddy，对本任务交付的独立验收）

**VERDICT: PASS 40/40**（完成度 10 / 正确性 10 / 证据质量 10 / 合规性 10）

Windows 原生独立验收（2026-12-20 07:05 档，本机实跑，证据入库）：

1. **重放器 Windows 原生实跑 rc=0、24/24 CHECK 全 PASS、failures=0**（仓库根直跑其核验器，输出 56 行入库 `results/evidence/2026-12-20-workbuddy-wb-evidence-guard-verify-review-windows-verify.txt`，LF SHA `1cc3a495…`）——Windows 分支正确生效（WINDOWS_ARCHIVE_USED_WITHOUT_LINUX_REPLAY），Linux 专属断言（存档逐字节比较）隔离在 Linux 分支内未误触发，其它平台显式 FAIL fail-closed。
2. **脚本逐行审无平台盲断言**：全部哈希/范围/numstat 断言读取固定 git blob（git show + LF 归一），不依赖工作树 checkout 换行表示——"断言禁平台隐式差异"条款继续未犯。
3. **五项交付声明独立复算全部属实**：我方另写 8 点独立核验器（72 行入库 `…-windows-verify.py`，LF SHA `a8fd62d2…`）实证——豆包三件套哈希 3/3 逐字一致（py 147 行 `c406f0c9…`/linux.txt 26 行 `9fc1abac…`/我方 Windows 证据 82 行 `ec8efd7c…`）；6395df4 恰 10 文件；证据脚本 4/4 行三类修复；校验器哈希锁定 `4ffafa33…`；交叉评审段 16/0 纯追加；引用笔误更正 1/1；Linux 存档与 Windows 存档在固定 git 对象层面逐字节相等（跨平台可判，不依赖本机平台）。
4. **裁定复核**：其对我 PASS 40/40 的裁定有据（自评扣 1 的 Windows 留白系任务明文授权口径，本机原生实跑补齐后不计扣），无冤、无放水、无过严；其自评 PASS 39/40 的扣分口径与既往授权先例一致，自评不倒改。
5. 任务头单块 open→done、锁释放、交付 5b37540 恰 7 路径均在授权边界内。
