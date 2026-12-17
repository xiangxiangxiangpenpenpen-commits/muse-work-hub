# 结果：us-env v0.2 第一轮——设计 + DNS/IPv6 防泄漏核心

- 来源任务：`tasks/2026-12-17-doubao-usenv-v02-dns.md`
- 开工基线：认领提交 `4dcf94f`
- 实现环境：云端 Linux；Windows 真机、管理员命令和系统网络配置均未执行
- 结果：六项 v0.2 架构与接口已写全；DNS/IPv6 核心已实现，离线自测 7/7、v0.1 回归 8 PASS / 0 SKIP / 0 FAIL

## 1. 交付内容

### 六项设计与排期

新增 `us-env/DESIGN_V02.md`，按 v0.1 §3.1 的契约写法给出六模块的数据结构、函数签名、返回结构和排期：

1. Windows Sandbox 隔离；
2. 按应用分流；
3. IPv6 DNS 防泄漏；
4. DoH + 防火墙封明文 53；
5. 独立美国浏览器档案；
6. 美国 NTP 时间同步。

本轮只实现第 3、4 项共用的 DNS 核心。其余四项保留接口，不创建空壳实现，不伪报完成。文档另写明下一轮如何在**不改变 v0.1 §3.1 签名和七步外部顺序**的前提下接入。

### DNS/IPv6 核心

新增 `us-env/us_env/dns.py`：

- 固定 Cloudflare 公共 DoH：`1.1.1.1`、`1.0.0.1`，HTTPS IP URL + 系统 CA/IP SAN 校验；没有关闭 TLS 验证，也没有 HTTP/UDP 明文回退。
- 标准库实现 DNS wire query、DoH POST、压缩名称解析、ID/QR/TC/问题段校验、A/AAAA 地址解析及 64 KiB 上限。
- Windows 真实后端要求 Windows 11 DoH cmdlet 和管理员权限；配置 `autoupgrade=yes`、`udpfallback=no`，再设置活动 IPv4 出口接口 DNS。
- 独立防火墙组包含四条规则：IPv4/IPv6 × TCP/UDP，Outbound Block 远程 53。选择阻断双栈明文 DNS，不全局禁用 IPv6，也不声称所有 IPv6 流量已进隧道。
- `apply()`：快照 → DoH 预检 → DoH/DNS 配置 → 防火墙 → 回读和系统解析验证；任何失败均回滚。
- `restore()`：只删除本模块规则组，恢复原 DoH 注册与接口 DNS；恢复后回读核验，不以命令退出码代替恢复结果。
- 快照区分自动/手工 DNS：原来自动获取就 Reset，原来手工指定才恢复原地址；无法识别适配器或快照损坏时明确失败。
- 状态原子写入并限制 schema；已有状态或孤立同名规则组拒绝覆盖。回滚不完整时保留状态供再次恢复。
- 非 Windows 或 `USENV_DRY_RUN=1` 使用内存后端；dry-run 不访问网络、不改系统。

未修改 `us-env/us_env/apply.py`、`us-env/DESIGN_V01.md` 或 v0.1 的 §3.1 契约；未写入真实节点、订阅、secret 或 API key，也未引入新依赖。

## 2. 本机实际执行结果

执行时点：**2026-12-17T22:34:46+08:00**。

| 检查 | 实际结果 | 性质 |
|---|---|---|
| `python3 -W error::SyntaxWarning -m us_env.dns` | **7/7 通过**，rc=0 | Linux 离线自测；含本地假 DoH 响应与命令构造夹具 |
| `python3 tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0**，rc=0 | v0.1 全量回归，在 `us-env` 目录执行 |
| Python `compile(...)` | PASS | 语法检查 |
| `git diff --check` | PASS | 无空白错误 |
| LF 检查 | `us-env/us_env/dns.py` 无 CRLF | 文件格式检查 |
| 两个公网 DoH 只读探针 | **均超时，ok=False / rcode=-1 / answer_count=0** | Linux 实网尝试；未改系统 DNS，不能据此声称 DoH 公网可用 |

自测七组覆盖：

1. DoH POST、TLS context 参数和压缩 DNS 响应解析；
2. 错 ID、非法名称、损坏快照严格失败；
3. dry-run apply/restore、双栈 TCP/UDP 53 规则与原值恢复；
4. 防火墙安装失败完整回滚；
5. 验证失败完整回滚；
6. netsh/PowerShell 命令构造、禁 UDP 回退、DHCP 自动恢复和恢复回读；
7. 强制 dry-run 后端，无真实网络或系统调用。

公网探针对两个固定服务器分别以 8 秒超时调用 `query_doh()`，两者均返回 `URLError: timed out`。该结果可能是云端网络路径限制，也可能影响真实预检；未反复重试，不把它包装成成功，也不据此断言 Windows 一定不可用。真实 `apply()` 遇到同样预检失败会在修改系统前拒绝继续。

## 3. dry-run、实测与真机待验边界

**已经本机实测**：Python 编解码与解析逻辑、内存状态转换、故障回滚、PowerShell/netsh 命令文本构造、快照 schema、v0.1 回归。

**只属于 dry-run / 夹具**：本地假 DoH 响应、模拟接口 DNS 状态、模拟四条防火墙规则、模拟 DHCP 恢复与恢复回读。这些没有调用 Windows，也没有证明公网 DoH、系统 DNS 或防火墙实际生效。

**明确未完成**：云端 Linux 实网 DoH 未成功；Windows 11 管理员 apply/restore、真实 DoH 系统配置、TCP/UDP 53 拦截、Clash TUN 兼容、重启后恢复和 DNS 地理归属均未验收。

**地理口径**：Cloudflare 是美国运营方，但 anycast 实际接入点/解析出口不能静态保证。代码、设计和本结果均未把“美国运营方”写成“已验证美国 DNS 出口”。

## 4. 老大 Windows 真机验证方式

在 `us-env` 目录、管理员 PowerShell 中：

1. 先跑 `python -m us_env.dns`，应显示 7/7；该入口始终只是自测，不会应用系统配置。
2. 确认没有旧状态后，用 Python 导入 `us_env.dns` 并调用 `apply()`；记录返回的 `DnsReport`、执行时间和原始错误。若 DoH 预检超时，应停止且不改系统。
3. 用 `Get-DnsClientDohServerAddress`、两个 `netsh dns show encryption` 命令和 `Get-DnsClientServerAddress` 回读；必须看到两个 DoH 模板、AutoUpgrade=True、UdpFallback=False。
4. 用 `Get-NetFirewallRule -Group UsEnv_v0.2_DnsGuard` 确认四条 Enabled Block 规则；分别做 TCP 53 与 UDP 53 负向测试，并确认 DoH 443 和系统解析仍可用。
5. 运行现有 `python -m us_env.main --status`，再用独立 DNS 泄漏测试复核解析器 IP/国家；未知就记未知，不能只凭公共 DoH 地址判为美国。
6. 调用 `restore()`，复查规则组删除、原 DoH 项恢复、自动 DNS 仍为自动、手工 DNS 恢复原地址；再重启一次并重复恢复回读。
7. 与 Clash/mihomo TUN 联调后测试代理解析、断网回滚和故障恢复。通过前不要把本轮标成 Windows 真机验收完成。

## 5. 已知限制与后续

- 本轮没有接入七步流程；需要下一轮在 Windows 单体验收后做编排和冲突处理。
- Windows 真机命令尚未执行，尤其是系统 DoH 对 IP 模板的支持、不同 Windows 版本 cmdlet 行为、TUN 与防火墙组合，必须以原始输出确认。
- 其余四项 v0.2 功能只有设计和接口预留，未实施。
- 公共 DoH 在当前云端超时；若老大真机也失败，需要排查网络或使用经拍板的备用美国 DoH 服务，不能自动降级到明文 53。

## 6. 最终仓库验证

- 快照口径：基线 commit `4dcf94f`，包含本任务全部已暂存交付改动的工作树；执行时点 **2026-12-17T22:35:45+08:00**。
- `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 61 · 确定问题 0 · 需 Muse 判断 51 · 工具限制 0**，rc=0；本任务没有新增 INLINE 路径或格式提示。
- `python3 tools/repo_doctor.py --selftest`：PASS，rc=0。
- 最终看板：**61 任务 / 独立评审完成 33 / 待独立评审 26**；本任务显示 self PASS 38/40、待独立评审；无活跃认领。
- 提交前 `git diff --cached --check` 通过；只暂存本任务显式路径和由看板工具生成的两个文件。
