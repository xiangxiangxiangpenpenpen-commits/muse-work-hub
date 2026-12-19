# 结果：交叉复核重放器平台守卫返工

- 任务：`2026-12-19-doubao-regressions-replay-guard`
- 返工对象：上一任务交付的 342 行交叉复核重放器，固定旧提交 `56c02d2`
- 返工依据：WorkBuddy 23:05 Windows 原生独立验收，固定评审提交 `2bbcdb6`
- 本轮环境：Linux；四套业务套件仍为离线 dry-run/selftest
- 结论：两处平台盲断言已修复，四项边界夹具齐全；Linux 原 35 项 CHECK 逐项不变，修复后 39/39 CHECK PASS。Windows 原生双绿由 WorkBuddy 下轮补齐。

## 1. 独立评审指认成立

WorkBuddy 入库的 Windows 原生输出为 **71 行**，LF SHA-256：`be740be6e49bed3b8d6519e33d88756a326c77f430a0e2746497597ac0a2f43c`。

该输出明确显示：旧脚本 rc=1、failures=2；apply、dns、realcheck 均通过，失败仅为：

1. verify_v01 的 Windows 实际输出与 Linux 存档不同，却无条件要求 archive_exact；
2. verify_v01 在 Windows 实际为 PASS 7 / SKIP 1 / FAIL 0，却被 Linux 8/0/0 硬编码断言拒绝。

其余 **33 项 CHECK 全 PASS**，固定哈希、路径、追加、看板和 repo-doctor 结论未受影响。问题属于重放器跨平台证据质量缺陷，不是四套业务功能失败。

## 2. 修复点

重放器仍在原路径，行数由 **342 → 429**；新 LF SHA-256：`17d1167a32518fb811b2a7ee07e0b687ea457b01365815361921be5591371ead`。

| 项目 | 修复后规则 |
|---|---|
| Linux verify_v01 | 继续要求与 Linux 存档逐字一致，并只接受 **8/0/0** |
| Windows verify_v01 | 不再要求等于 Linux 存档；只接受 **7/1/0** |
| 其它平台 | 打印 `CHECK ... SKIP · unsupported platform; not accepted`，计入 failures，最终不放行 |
| apply / dns / realcheck | Linux 与 Windows 均保留逐字存档核验；Windows 依据为 23:05 原生输出第 52–60 行三套 archive_exact=True 且 CHECK 全 PASS |
| 计数防伪 | 汇总 PASS/SKIP/FAIL 与对应逐项行数必须同时等于平台期望，单改汇总不能通过 |

Linux 下 CHECK 名称沿用旧值；Windows 使用明确的 Windows 检查名，避免把 Windows 输出标成 Linux 结果。

## 3. 四项合成边界夹具

| 夹具 | 预期 | 本轮 Linux 执行结果 |
|---|---|---|
| Windows 7/1/0 正例 | 接受 | PASS |
| Linux 8/0/0 正例 | 接受 | PASS |
| Darwin 等其它平台 | 返回 None，实际运行路径打印 SKIP 并计失败 | PASS |
| Windows、Linux 汇总计数被篡改 | 两平台均拒绝 | PASS |

夹具直接调用重放器内的同一判定函数，不另写一套与业务复跑无关的判断逻辑。

## 4. Linux 语义不变与确定性

- 修复后连续两次运行均 **rc=0**，75 行输出逐字一致。
- 全部 **39/39 CHECK PASS**，其中新增 4 项为 fixture。
- 过滤四项 fixture 后，旧 **35 项 CHECK 的名称、顺序、PASS 结果逐项完全一致**；没有借返工修改任何 Linux 期望值。
- apply 9/9、dns 9/9、realcheck 5/5、verify_v01 Linux 8/0/0，四套进程均 rc=0，输出与既有 Linux 存档逐字一致。
- 新 Linux 输出：`results/evidence/2026-12-19-doubao-regressions-replay-guard-linux.txt`
  - **75 行**
  - LF SHA-256：`cbd079a8587aa28182e88248626cd6e82224d1b02ff63d08730e601f56bca9bd`
- 旧 71 行 Linux 存档未修改；本次返工输出另存，避免倒改历史证据。

## 5. 历史结果纯追加与改动边界

- 上一任务结果文件末尾新增“返工落实”段，Git numstat 相对 `56c02d2` 为 **15/0**；旧版 LF 字节是当前版本完整前缀。
- 未修改上一任务自评、WorkBuddy 独立评审或既有 Windows 证据。
- 业务实现、design、agent-hub、其它重放器均未改。
- 本任务新增独立结果、自评和 Linux 输出；看板与索引按任务状态刷新。

## 6. 验证边界

Windows 原生双绿复跑由 WorkBuddy 下轮补齐。本轮只证明 Linux rc=0、39/39 CHECK PASS 和分支夹具正确，**不预写 Windows rc=0 或 failures=0**。四套本机复跑均为 dry-run/selftest，未访问真实节点，未执行真实 apply/restore、DNS、防火墙或系统配置修改。
