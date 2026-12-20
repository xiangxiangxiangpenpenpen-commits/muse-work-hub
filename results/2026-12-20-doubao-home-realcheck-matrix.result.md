# 结果：2026-12-20-doubao-home-realcheck-matrix

## 1. 交付范围

已新增 `us-env/REAL_MACHINE_CHECKLIST_HOME.md`，并完成可选的 `us-env/tools/real_machine_check.py` 家庭版只读预检增强。本任务只编写人工验收材料、只读代码和离线证据，**没有安装 Sandboxie、连接真实节点、启动真实浏览器、修改 DNS/TUN/防火墙/注册表，或执行真实 apply/restore**。

清单共 12 个验收项，每项均有“执行人 / 目的 / 前置条件 / 受控操作步骤 / 预期结果 / 证据记录方式 / 失败判定”，并逐项注明“由老大在受控环境人工执行”：

| 编号 | 验收内容 | 关键覆盖 |
|---|---|---|
| 01 | Sandboxie 安装与核对 | 官方稳定版、安装包/Start/驱动签名、版本、服务、浏览器、升级/卸载/服务恢复 |
| 02 | 安装前后预检对照 | 旧 Pro 闸门 `UNSUPPORTED_EDITION` 与家庭版 Sandboxie 后端分开判定；Start/SbieIni/版本和许可记录 |
| 03 | GUI 一键隔离全链 | 核心九步、Sandboxie 配置/回读/启动、`phase=isolated`、状态摘要与失败回滚 |
| 04 | 浏览器进程归属 | `/listpids`、映像路径、StartTime、同名宿主对照、Chrome/Edge 分组 |
| 05 | 文件写入边界 | 浏览器写入虚拟化、宿主无新增文件、个人目录不可写、Canary 哈希 |
| 06 | 宿主数据拒绝读取 | Chrome/Edge User Data 与个人目录 ClosedFilePath、浏览器及独立探针 |
| 07 | 注册表边界 | ClosedKeyPath 拒绝读取、非闭键虚拟化、宿主正反向回读 |
| 08 | 来宾网络与防泄漏 | 宿主/来宾独立出口、EDNS、DoH、双栈 TCP/UDP 53、代理停止无直连、时区一致 |
| 09 | 一键恢复与回滚 | 终止/删除、异步内容根独立回读、配置和档案残留、核心基线、恢复点清理 |
| 10 | 脱敏抽查 | 状态/日志/GUI/证据无 raw、secret、密码、订阅和登录态，扫描输出不泄密 |
| 11 | 未交付标注 | 首屏、隔离、失败、恢复 UNKNOWN 全程保持未交付和 `delivered=false` |
| 12 | 真实异常矩阵 | 异常退出、重启、核心/沙箱/档案/最终校验故障、回滚中再失败、dry-run 状态隔离 |

证据统一使用 `results/evidence/real-machine/`、UTC 时间戳和 sidecar 哈希；文本采用 LF SHA-256，安装包/截图/抓包等二进制采用原始字节 SHA-256。每项给出了 `home-<STAMP>-<编号>-<项目>` 命名建议。

## 2. 只读预检增强

`real_machine_check.py` 新增 `collect_home_sandboxie()` 和 `home_sandboxie` 报告段：

- 调用既有 `sandboxie_backend.preflight()`，不另造安装/版本探测逻辑；记录安装是否探测到、`Start.exe` 与 `SbieIni.exe` 是否存在、Sandboxie 版本及原始能力报告。
- 新增 `HOME_READY_FOR_MANUAL_ACCEPTANCE`、`HOME_NOT_READY`、`HOME_COLLECTION_INCOMPLETE`、`HOME_NOT_COLLECTED`、`NOT_WINDOWS` 等明确状态；`acceptance_passed` 始终为 false。
- 旧七类 `precheck.status` 与家庭版状态分离，旧 `READY_FOR_MANUAL_ACCEPTANCE` 不再被误读为家庭版可交付。
- 默认实际 Windows 只读探测允许执行；`windows=True` 的模拟测试只有显式注入 `home_probe` 才运行，避免自测意外查询真实机器。
- 查询异常失败关闭为 `HOME_COLLECTION_INCOMPLETE`，只记录异常类型和稳定错误码；未提供 `deployment_record` 时保留 `LICENSE_UNKNOWN`。
- selftest 续增 `[6/7]`、`[7/7]`；保留旧输出标识 `dry-run 自测通过 5/5`，另报家庭版扩展 2/2、累计 7/7，既有回归无需修改。

## 3. 源码核对发现的真机门禁（已写入清单）

1. GUI `home_engage()` 未向 `engage()` 传部署许可记录，真实预检会因 `LICENSE_UNKNOWN` 失败关闭；直接后端传记录不等于 GUI 已接线。
2. 当前进程身份函数只核对沙箱 PID 枚举，映像路径/StartTime 仍需真机补证和实现闭环。
3. 当前 `engage()` 未见来宾出口、DNS、DoH、53 或代理停止无直连的独立在线校验，不能以宿主结果或 `phase=isolated` 代替。
4. 真实 `delete_sandbox` 后固定保留 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`；清理计划还缺独立内容根回读，配置节/事务档案残留必须实测。UNKNOWN 时恢复点不得清除。

这些是清单需要暴露的当前实现边界，本任务没有越权修改 GUI、核心或 Sandboxie 适配器，也没有把它们写成已修复。

## 4. 实际执行验证

### 4.1 清单与只读扩展核验

实际运行：

```bash
python3 results/evidence/2026-12-20-doubao-home-realcheck-matrix-verify.py
```

结果：**43/43 PASS、rc=0**。包括 12 项六要素/人工执行/证据命名检查、十组关键覆盖、证据哈希与未交付口径、工具语法和模拟查询门禁、只读 selftest、保护路径 `git diff` 检查。输出含 `REPLAY_PLATFORM=Linux` 和 `REAL_MACHINE_EXECUTED=False`，不是 Windows 真机证据。

### 4.2 selftest

`python3 us-env/tools/real_machine_check.py --selftest` 实际 rc=0：既有五项 PASS，新增两项 PASS，累计 **7/7**。覆盖未安装/缺 SbieIni/版本 UNKNOWN、安装与版本合成回显、摘要和记录、查询异常 INCOMPLETE；全部使用合成探针。

### 4.3 既有十组回归

实际复跑 `2026-12-20-doubao-home-isolation-orchestration-regressions.py`：**10/10 PASS、FAIL 0、rc=0**。apply 9/9、dns 9/9、realcheck 旧口径兼容且扩展 7/7、verify_v01 PASS 8/SKIP 0/FAIL 0、Sandboxie 合成 90/90、main v0.3 26/26、GUI 6/6、GUI v0.3 9/9、后台时区门禁 4/4、diagnostics 5/5。

Windows 11 原生重放仍待 WorkBuddy/受控环境执行；Linux 输出不得冒充 Windows 结果。真实 Sandboxie、浏览器、节点、出口 IP/DNS、文件和注册表真机证据仍为零。

## 5. 复现命令

仓库根目录：

```bash
python3 us-env/tools/real_machine_check.py --selftest
python3 results/evidence/2026-12-20-doubao-home-realcheck-matrix-verify.py
python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
```

Windows PowerShell 可将 `python3` 换成 `python`。这些命令只运行离线自测/静态核验；清单中的真实步骤只能由老大按项人工执行。

## 6. LF SHA-256

哈希口径：CRLF/CR 统一为 LF，其它字节不变。

- `us-env/REAL_MACHINE_CHECKLIST_HOME.md`：`a9ecf13a5faa02d932504c4cb8faa799b4f0897411eebfe02942529b4ac185d3`，242 行。
- `us-env/tools/real_machine_check.py`：`629229e1779b10b627ac01b7f04729b826cc967312f27b1d6b7bddfcde54a5ae`，551 行。
- `results/evidence/2026-12-20-doubao-home-realcheck-matrix-verify.py`：`ded6bc6e580a79fe61c196a21c851d5763d6f0f2f15a4a4e332b14bf05f0047f`，105 行。
- `results/evidence/2026-12-20-doubao-home-realcheck-matrix-verify.txt`：`86ae2348229c9888e0135ca5205224a1c17e16225dda0254d562f3030ba20cf9`，59 行，43/43 PASS。
- `results/evidence/2026-12-20-doubao-home-realcheck-matrix-regressions.txt`：`e042d74867a8c4886400537d80192055082743b1258dd8188a23f8a8cfcab8b9`，242 行，10/10 PASS。

只读边界复核：

- `apply.py`：`45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6`，未改。
- `home_isolation.py`：`367e403524e7713c3fb2edbc7f092a8787ad003567439c5d4ea660cf9cf7af2b`，未改。
- `sandboxie_backend.py`：`7f81cd9b3c27ef0b9c2e886b8125cda27124bf2acffd8df00eb092677b415ebe`，未改。
- `gui.py`：`657c243bca2b193eebef8c603944e6ee677a691a92c801340055b174829d25d0`，未改。
- 既有 `REAL_MACHINE_CHECKLIST.md`：`e0b7e01343ad7cf747c7318e1f2ab70a30fac3479b0042631bfed0e27b0bc771`，未改。
- `DESIGN_V04_HOME_ISOLATION.md`：`9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6`，未改；DESIGN_V01/V02/V02_ROUND3 与 `agent-hub/` 也由核验器确认无工作区差异。

交付闭环文件（任务置 done、锁释放和看板刷新后）：

- 任务文件：`5168611527821e1137ec43a62ba51cd896c1d2519075b17f1c30ee80f2a3840e`。
- 自评文件：`7533b304bd48b4c53af80e897ace44c4b4fe691f726a5cf74aae7978c88707d5`。
- `results/INDEX.md`：`239326e1cc68d08a391432a201816baa8506b3ef70305bd3a1c9e4bab1218af1`。
- `status.html`：`86dea53ff5230ddbe6df4fa56271fcfe1f092453a94c761cf6f5478f618e39b7`。

## 7. 结论与下一步

本任务的“真机矩阵验收清单 + 可选只读预检增强”已完成，自评见对应 review。下一步不是摘牌，而是由老大按清单在受控 Windows 11 家庭版环境人工执行，并将 FAIL/BLOCKED/UNKNOWN 原样反馈；全项真实证据和 WorkBuddy 独立验收通过前，GUI 继续保持“真机验收前未交付”。
