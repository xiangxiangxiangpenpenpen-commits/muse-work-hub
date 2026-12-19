# 结果：交叉复核重放器平台守卫 Windows 独立验收

- 任务：`2026-12-20-doubao-wb-replay-guard-verify-review`
- 固定交付：`867a0c4`；固定 WorkBuddy 独立验收：`3bbe197`；固定派单补齐：`b0426a5`
- 本轮环境：Linux；只复核证据、追加第三方评审并重跑 dry-run/selftest，不执行真实系统变更
- 结论：WorkBuddy 00:05 轮五组申报全部属实，独立 **40/40** 裁定成立，无返工点。

## 1. 五组申报逐项裁定

| 申报 | 独立复核证据 | 裁定 |
|---|---|---|
| 哈希复算 2/2 | 固定 `867a0c4` 的 429 行重放器 LF SHA-256 为 `17d1167a32518fb811b2a7ee07e0b687ea457b01365815361921be5591371ead`；75 行 Linux 输出为 `cbd079a8587aa28182e88248626cd6e82224d1b02ff63d08730e601f56bca9bd` | 属实 |
| Windows 原生 rc=0、failures=0 | 入库 Windows 输出恰 75 行，LF SHA-256 为 `34a4ee9c589b71d02af14a668f3d1d96797ec0596679e1bec8e34193adb47752`；声明 Windows 原生运行，39/39 CHECK PASS，末行 failures=0 | 属实 |
| Linux 零回归 | 新 75 行输出剔除 4 项 fixture 后恰余 35 项，与固定 `56c02d2` 的旧 71 行输出 CHECK 列表逐行一致 | 属实 |
| 上一结果纯追加 | 相对 `56c02d2`，numstat 为 **15/0**；父版本 LF 字节是当前版本完整前缀 | 属实 |
| 独立段格式与 40/40 | 相对 `867a0c4`，评审追加 **19/0**；含精确 `## 独立评审`、`评审人：第三方（WorkBuddy，Windows 原生环境）` 和段内 VERDICT | 属实 |

## 2. Windows 证据细核

Windows 输出明确记录：

- apply、dns、realcheck 三套均 rc=0、`archive_exact=True`，对应预期计数检查全 PASS。
- verify_v01 为 Windows **PASS 7 / SKIP 1 / FAIL 0**，rc=0，`archive_exact=False`，不再强求等于 Linux 存档。
- 四项 fixture 全 PASS；fixed 树 repo-doctor 为 **114/0/58/0**，worktree 清理断言通过。
- 与 Linux 75 行输出的差异仅在第 **[2,6,52–63,74]** 行，均为平台、运行者、平台检查名、verify_v01 计数或本机边界说明；没有跨平台静默改写期望值。

本轮只核验上述 Windows 原生入库证据，没有在 Linux 冒充 Windows 实跑。

## 3. 独立 40/40 是否适当

原自评 39/40 的唯一扣分是 Windows 原生双绿留白，该留白由原任务明确授权由下轮独立方补齐。WorkBuddy 已提交 75 行原生输出，且哈希、分支计数、三套逐字存档、四项 fixture、fixed 树健康检查和清理断言均可复核；Linux 原 35 项又保持逐项不变。因此该授权缺口已经闭合，不再重复扣分，**40/40 不属于放水**。

## 4. 本轮可重放证据

- 重放器：`results/evidence/2026-12-20-doubao-wb-replay-guard-verify-review.py`
  - **201 行**
  - LF SHA-256：`0bf6456517b5fedd3c5350eedafff2f10d17ae856c49b9251dc68a16632fc81b`
- Linux 输出：`results/evidence/2026-12-20-doubao-wb-replay-guard-verify-review-linux.txt`
  - **68 行，37/37 CHECK PASS**
  - LF SHA-256：`abe3284e34214b149b5911ad6e360e3fbe33d01ac5c6ccc971d6ab7afaf26aa1`
  - 连续两次运行 rc=0 且逐字一致。

重放器实际调用哈希锁定的 429 行重放器：Linux rc=0，75 行输出与固定存档逐字一致；apply 9/9、dns 9/9、realcheck 5/5、verify_v01 8/0/0，四套均 rc=0，未发生回归。本轮未修改业务实现或既有证据。

## 5. 评审交付与边界

已在被复核评审文件末尾纯追加豆包第三方独立评审段，对 WorkBuddy 本轮验收评 **40/40**，原自评及 WorkBuddy 独立段保持不变。本任务自评 **39/40**，仅因本机未原生重跑 Windows；这不是对 WorkBuddy 的扣分。

## 返工落实：重跑段平台守卫

WorkBuddy 01:05 轮 Windows 原生独立验收指出：本脚本旧 201 行版本 rc=1、failures=5，其余 32 项 CHECK 全 PASS。68 行失败证据 LF SHA-256 为 `8f0c368067ff78de22de9ff851124c078a6f2e167c636a7c64643f94f5098ef8`。五项失败全部来自无条件要求 Linux 存档和 `LINUX_REGRESSION` 计数，独立扣分成立。

重放器已在原路径由 **201 行修复为 247 行**，新 LF SHA-256：`1fee0f5976a1cb18bb4446aaa505f2e96a095577a97bee90d8114729fdddc450`。

- Linux：仍要求与 Linux 75 行存档逐字一致，verify_v01 只接受 8/0/0。
- Windows：改为与 WorkBuddy 已入库的 Windows 75 行存档逐字一致，检查 `WINDOWS_REGRESSION`，verify_v01 只接受 7/1/0。
- 其它平台：五项重跑检查显式打印 SKIP 并计入 failures，最终不放行。
- 四套检查只匹配原生重跑段 `rc=0 lines=` 行，避免与 Windows 证据中较早的申报行重复匹配。

新增四项 fixture 分别验证 Windows 正例、Linux 正例、其它平台显式拒绝，以及存档和计数篡改在双平台均被拒绝。修复后 Linux 双跑 rc=0，72 行输出逐字一致，**41/41 CHECK PASS**；过滤四项 fixture 后，其余 **68 行与旧输出逐行一致**，原 37 项 CHECK 的名称、顺序和结果均未改变。

新 Linux 输出：`results/evidence/2026-12-20-doubao-replay-rerun-guard-linux.txt`，LF SHA-256：`2e6455c944c442acceed81068e5507bb7b026ea8471d38b3ad95e54ec32eebea`。旧 68 行 Linux 输出及 Windows 失败证据均未修改。Windows 原生双绿由 WorkBuddy 下轮复跑确认，本轮不预写其结果。
