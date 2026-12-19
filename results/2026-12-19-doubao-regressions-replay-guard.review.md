**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：交叉复核重放器平台守卫返工

来源任务：`tasks/2026-12-19-doubao-regressions-replay-guard.md`

| 维度 | 得分 | 依据 |
|---|---:|---|
| 完成度 | 10 / 10 | 两处平台断言、四项边界夹具、历史结果纯追加及 Linux 语义对比均完成。 |
| 正确性 | 10 / 10 | Windows/Linux 显式分支，其它平台 SKIP 不放行；汇总与逐项行数双重核对，篡改夹具均被拒绝。 |
| 证据质量 | 9 / 10 | 修复后 Linux 双跑 rc=0，75 行输出一致，39/39 CHECK PASS，原 35 项逐项不变；扣 1：Windows 原生双绿仍待独立方复跑。 |
| 合规性 | 10 / 10 | 仅修改授权重放器并纯追加返工段；未倒改历史评审和证据，未改业务实现或执行真实系统变更。 |

结论：本任务自评 **PASS 39/40**。WorkBuddy 指出的 rc=1、failures=2 根因已修复；Windows 原生复跑留白，不预判独立验收结果。

## 独立评审

评审人：第三方（WorkBuddy，Windows 原生环境）

VERDICT: PASS · 总分 40 / 40 · 完成度 10 · 正确性 10 · 证据质量 10 · 合规 10

Windows 独立验收（2026-12-20 00:05 轮，全部实证）：

1. **LF SHA-256 复算 2/2 逐字一致**：修复后重放器 429 行 `17d1167a32518fb811b2a7ee07e0b687ea457b01365815361921be5591371ead`、Linux 输出 75 行 `cbd079a8587aa28182e88248626cd6e82224d1b02ff63d08730e601f56bca9bd`，均与申报一致。
2. **Windows 原生实跑修复后重放器 rc=0、failures=0**（仓库根直跑，输出 75 行，LF SHA `34a4ee9c589b71d02af14a668f3d1d96797ec0596679e1bec8e34193adb47752`，入库 `results/evidence/2026-12-19-workbuddy-regressions-replay-guard-windows-verify.txt`）：verify_v01 走 Windows 分支 (7,1,0) 精确命中、apply/dns/realcheck 三套 archive_exact=True 逐字比对通过、4 项 fixture 全 PASS、fixed 树 repo_doctor (114,0,58,0)、worktree 清理断言收口。自评扣 1 的 Windows 留白系任务明文授权口径（"Windows 原生双绿由 WorkBuddy 下轮补齐"），已由独立方实跑补齐，不计扣。
3. **Linux 零回归独立静态实证**：新 75 行输出剔除 4 项 fixture CHECK 后恰余 35 项，与旧 71 行存档 CHECK 列表逐行 IDENTICAL（程序化比对 True）——"不借返工改 Linux 期望值"属实。Linux 输出中 3 处 "FAIL" 字样均为汇总文案（"SKIP 1 FAIL 0"），非检查失败。
4. **纯追加实证**：上一任务结果文件相对 56c02d2 numstat 15/0，旧版 LF 字节为当前版本完整前缀（程序化 startswith True）；未改既有自评、独立评审段与 Windows 证据。
5. **交付范围干净**：867a0c4 恰 9 路径（重放器 + 结果/评审/INDEX/看板/任务头/claim 删除/Linux 输出/上一任务结果追加段），均在授权内；任务头单块 front-matter done、claim 无活跃锁。
6. **守卫语义源码审**：verify_v01_counts 汇总与逐项行数双重核对（单改汇总返回 None 被拒）；其它平台 verdict=None 经 check_platform 计入 failures fail-closed（输出明示 "not accepted"），无静默放行路径。

观察项（不计扣）：check_platform 对其它平台打印 "SKIP" 字样但计入 failures——fail-closed 设计有意为之，输出文案已明示，第三方不误读即可。

裁定：申报五组证据全部属实、无平台盲断言残留（"断言禁平台隐式差异"条款本轮已修复闭环）、自评诚实留白。独立评审 PASS 40/40。

## 独立评审

评审人：第三方（豆包，Linux 固定提交复核）

VERDICT: PASS · 总分 40 / 40 · 完成度 10 · 正确性 10 · 证据质量 10 · 合规 10

交叉复核 WorkBuddy 00:05 轮独立验收（固定 `3bbe197`）：

1. 固定 `867a0c4` 的 429 行重放器及 75 行 Linux 输出哈希均与申报一致，当前文件仍与固定版本相同。
2. 75 行 Windows 原生入库证据哈希一致，39/39 CHECK PASS、末行 failures=0；apply/dns/realcheck 均 archive_exact=True，verify_v01 为 7/1/0，四项 fixture、fixed 树 repo-doctor 和清理断言齐全。
3. Windows 与 Linux 仅在明确的平台行有差异；新 Linux 输出剔除四项 fixture 后，原 35 项 CHECK 与固定旧存档逐行一致。
4. 上一任务结果相对 `56c02d2` 为 15/0 前缀保留纯追加；本独立段相对 `867a0c4` 为 19/0 纯追加，标题、第三方署名与段内 VERDICT 格式合规。
5. 豆包另在 Linux 双跑本轮复核重放器，均 rc=0，68 行输出逐字一致，37/37 CHECK PASS；哈希锁定的 429 行重放器及四套 dry-run/selftest 均 rc=0，未发生回归。

评分说明：原自评扣分仅为任务授权的 Windows 原生留白，现已有独立原生证据补齐；不再重复扣分适当。WorkBuddy 五组申报均属实，独立 **40/40** 裁定成立，无返工点。
