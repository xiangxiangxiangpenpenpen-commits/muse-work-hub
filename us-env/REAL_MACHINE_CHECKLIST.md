# us-env v0.2 Windows 真机验收清单

本清单对应 `DESIGN_V02.md` §6 的七类真机验收。它只供老大在自有、可恢复的 Windows 11 测试机上**手动执行**；豆包和预检脚本不会远程执行真实 apply/restore、防火墙或 DNS 修改命令。

## 0. 记录规则与共同回滚口径

1. 在仓库根目录先运行只读预检：

   ```powershell
   python us-env/tools/real_machine_check.py
   ```

   脚本只采集 Windows 版本、管理员状态、`USENV_DRY_RUN`、Clash 进程、TUN/适配器和 DNS 快照，不调用真实 apply/restore。`READY_FOR_MANUAL_ACCEPTANCE` 仅表示可开始人工验收，不表示验收通过；`NOT_WINDOWS`、`NOT_ADMIN`、`DRY_RUN_ENV_PRESENT`、`COLLECTION_INCOMPLETE` 均须先如实记录和处理。

2. 在生成的 `results/evidence/real-machine/precheck-<UTC时间戳>.md` 对应编号下填写。每条命令记录执行时间（含时区）、完整原始输出和退出码，不只写“成功”。也可以另存同目录 `.txt`，但必须从记录文件链接到它。
3. 七项初始均为 `UNKNOWN`。查不到的国家、地址、延迟、TUN 状态、DNS 泄漏或恢复状态必须保持 `UNKNOWN/null`，不能用 dry-run、固定公共 DNS IP、运营方注册国家或静态检查代替。
4. 任一 apply/验证步骤失败，立即在**管理员终端、`us-env` 目录**手动执行并保存完整输出：

   ```powershell
   python -m us_env.main --restore
   ```

   正确顺序是先撤 DNS 核心（报告首步 `restore_dns_core`；若核心无快照则为 `skip_dns_core_no_snapshot`），再恢复 v0.1 的 Kill Switch、地区、DNS/TUN/节点，最后严格清理 DNS 缓存（末步 `flush_dns_cache`）。若任一步报错，不要删除两个状态文件或重启掩盖现场；保留 `%LOCALAPPDATA%/UsEnv/dns-state.json`、`%LOCALAPPDATA%/UsEnv/apply-state.json`（或 `USENV_STATE_DIR` 下对应文件），重复 restore 并记录每次原始输出，必要时按预检 DNS 快照人工核对。
5. 哈希统一为 **SHA-256、LF 归一化**：先把 CRLF/CR 换成 LF，再计算，其它字节不变。预检记录附有同名 `.sha256`；手工修改后需重算。可用：

   ```powershell
   python -c "from pathlib import Path; import hashlib; p=Path(r'待填文件路径'); b=p.read_bytes().replace(b'\r\n',b'\n').replace(b'\r',b'\n'); print(hashlib.sha256(b).hexdigest(), p)"
   ```

以下命令除特别说明外均在 `us-env` 目录执行；真实 apply/restore 均使用管理员终端。

## 1. 管理员 apply / restore

- **操作**：依次执行并完整保存输出：

  ```powershell
  python -m us_env.main --status
  python -m us_env.main --apply
  python -m us_env.main --status
  Get-DnsClientDohServerAddress | Where-Object { $_.ServerAddress -in @('1.1.1.1','1.0.0.1') } | Format-List
  Get-NetFirewallRule -Group UsEnv_v0.2_DnsGuard | Select-Object DisplayName,Enabled,Direction,Action,Protocol,RemotePort | Format-Table -AutoSize
  python -m us_env.main --restore
  python -m us_env.main --status
  ```

- **预期判据**：apply 为真实模式且 `ok=true`，成功步骤严格为 `snapshot → switch_node → set_tun → set_dns → enable_kill_switch → flush_dns_cache → live_geo → set_region → verify`；`set_region` 必须位于防泄漏、清缓存和真实美国 GeoIP 之后，真实出口非 US、GeoIP 异常或时区缺失/不可映射均不得成功。两个 DoH 项均为 `AutoUpgrade=true`、`UdpFallback=false`，独立组中 IPv4/IPv6 × TCP/UDP 共四条出站 Block 规则。restore 先撤 DNS 核心，随后回读 Kill Switch/地区/DNS/TUN/节点恢复，末步为 `flush_dns_cache`；自动 DNS 与手工静态 DNS 均按各自原值恢复。
- **未知口径**：公网国家、DNS 国家、节点延迟或 TUN 任一未获得时保持未知，`ok` 不得据此伪报成功；`status.dns_core` 的状态文件检查不等于 Windows 配置已回读。
- **记录位置**：生成记录文件的 `01. 管理员 apply/restore`。
- **失败回滚**：停止后续项，执行共同 restore；保存失败阶段及核心先撤、v0.1 后恢复的原始输出。

## 2. 断网 / 命令失败回滚

- **操作**：先保存第 1 项预检快照。断网子项由老大手动禁用测试网络后执行 `python -m us_env.main --apply`，保存错误和退出码，再恢复网络并执行 restore。命令失败子项须在可恢复快照测试机上，由老大选择一个可控的真实命令失败点，记录失败发生在九步中的哪一步及完整错误；随后 restore。非管理员早期拒绝、DoH 预检失败只能证明“修改前失败”，不能冒充“部分应用后的回滚”。
- **预期判据**：核心在第 4 步失败时核心先自回滚，外层继续恢复 v0.1；核心成功后若 Kill Switch、清缓存、GeoIP、地区或 verify 失败，外层先 `dns_core.restore()` 再 `backend.restore(snapshot)`，最后仍必须尝试 `flush_dns_cache`。任一撤销失败不得跳过后续安全项；最终无本轮新增 DNS/DoH/四条防火墙规则或 v0.1 TUN/节点残留，且清缓存成功才清理恢复点。恢复或清缓存失败、回读 UNKNOWN 时状态文件必须保留供重试。
- **未知口径**：若没有安全可控的真实命令失败注入手段，该子项保持 `UNKNOWN`，不得用 dry-run 故障注入判真机 PASS。
- **记录位置**：`02. 断网或命令失败回滚`。
- **失败回滚**：保留现场并执行共同 restore；重复恢复也必须遵循核心先撤、v0.1 后恢复，不得手删状态文件冒充成功。

## 3. 重启后恢复

- **操作**：真实 apply 成功后确认两个状态文件存在并记录时间，重启 Windows；重启后先运行只读预检和 `python -m us_env.main --status`，再执行 `python -m us_env.main --restore`，最后回读 DNS、DoH、防火墙组、TUN/节点。
- **预期判据**：重启不清空待恢复状态；跨进程 restore 仍能先撤 DNS 核心，再恢复 v0.1 原值。只有回读确认恢复完整后状态文件才清理。
- **未知口径**：状态文件存在只说明有待恢复快照，不证明重启后的 Windows 配置仍与 apply 后一致；回读失败保持 `UNKNOWN`。
- **记录位置**：`03. 重启后恢复`，粘贴重启前后时间、预检和 restore 输出。
- **失败回滚**：不要再次 apply 覆盖快照；直接按共同 restore 重试并保留所有输出。

## 4. Clash TUN 联调

- **操作**：启动本机 Clash/mihomo 后运行预检，确认进程名与适配器原始快照；真实 apply 后执行：

  ```powershell
  python -m us_env.main --status
  Get-NetAdapter -IncludeHidden | Where-Object { $_.Status -eq 'Up' -and $_.InterfaceDescription -match 'TUN|TAP|Mihomo|Clash|Wintun' } | Format-List Name,InterfaceDescription,Status
  ```

  随后验证实际代理节点切换、TUN DNS 劫持和流量可用性，再 restore 并复查。
- **预期判据**：真实状态 `tun=true` 有实际适配器与 Clash 运行时共同支持，节点切换、TUN DNS 和 DNS 核心可共存；restore 后恢复原节点、TUN 与 DNS。预检的 TUN 探测口径与 `apply._tun_status()` 相同，但“检测到适配器”本身不等于联调通过。
- **未知口径**：无适配器、Clash API、真实延迟或出口信息时保持未知，不能用 dry-run 的 `tun=true` 代替。
- **记录位置**：`04. Clash TUN 联调`。
- **失败回滚**：执行共同 restore；若 Clash 核心异常，保留输出，先完成 DNS 核心恢复，再恢复 v0.1/Clash 原状态。

## 5. TCP / UDP 53 实测

- **操作**：真实 apply 后分别执行 IPv4/IPv6 TCP 探测并保存输出：

  ```powershell
  Test-NetConnection 1.1.1.1 -Port 53
  Test-NetConnection 2606:4700:4700::1111 -Port 53
  Get-NetFirewallRule -Group UsEnv_v0.2_DnsGuard | Get-NetFirewallPortFilter | Format-Table Protocol,RemotePort
  ```

  UDP 用老大熟悉的抓包工具在测试接口抓包，过滤器可用 `udp.port == 53`；再对 `1.1.1.1` 与 `2606:4700:4700::1111` 发起直接 DNS 查询，保存查询原始输出及对应抓包。四组 TCP/UDP × IPv4/IPv6 均须单独记录。
- **预期判据**：TCP `TcpTestSucceeded=false` 且抓包/规则与阻断一致；UDP 直接明文 53 查询无可用明文响应，抓包能支持该结论。DoH 443 仍可独立成功。仅看到超时但无法排除断网、路由或目标不可达时，不判防火墙通过。
- **未知口径**：IPv6 本身不可用、抓包缺失或协议路径不确定时对应子项为 `UNKNOWN`；不能用四条规则存在代替实际阻断。
- **记录位置**：`05. TCP/UDP 53 实测`，分别粘贴四条路径的输出和抓包文件名。
- **失败回滚**：执行共同 restore，确认测试后没有遗留额外抓包规则或手工防火墙规则。

## 6. DoH 443 实测

- **操作**：真实 apply 后执行：

  ```powershell
  Test-NetConnection 1.1.1.1 -Port 443
  Test-NetConnection 1.0.0.1 -Port 443
  python -c "from us_env.dns import query_doh,DOH_SERVERS; [(lambda r: print(s.address, r.ok, r.addresses, r.error))(query_doh(server=s)) for s in DOH_SERVERS]"
  Resolve-DnsName example.com -Type A -DnsOnly
  ```

- **预期判据**：两个固定服务器 TCP 443 可达，两次 DoH 查询 `ok=true` 且返回 A 地址；系统解析成功。TLS 默认验证保持开启，`autoupgrade=yes`、`udpfallback=no`，不得通过 HTTP/UDP 明文回退凑成功。
- **未知口径**：443 可达不等于 DoH 响应有效；任一查询失败原样记录 `ok=false/error`。公共 DNS 地址本身不证明解析器地理归属。
- **记录位置**：`06. DoH 443 实测`。
- **失败回滚**：若为 apply 内验证失败，让事务自动回滚后立即核对；其它失败执行共同 restore，不关闭 TLS 验证重试冒充通过。

## 7. 独立 DNS 归属探针

- **操作**：真实 apply 后分别保存出口与 EDNS 解析器原始返回，并运行状态查询：

  ```powershell
  python -m us_env.main --status
  Invoke-RestMethod https://edns.ip-api.com/json/ | ConvertTo-Json -Depth 6
  ```

  将出口国家代码与探针实际返回的 DNS resolver 国家代码比较；必要时按状态错误提示补做解析器 IP 的独立归属查询，原样保存来源与时间。
- **预期判据**：真实出口国家和真实 DNS resolver 国家均有返回值且一致，`dns_leak=false` 才有依据；恢复后再次记录，确认返回原网络解析路径。不能把 Cloudflare 服务器地址或其运营方注册国家当作 resolver 实际落地国家。
- **未知口径**：EDNS 无 resolver、国家字段缺失、请求失败或出口国家未知时，`dns_leak`/归属结论保持 `UNKNOWN`；单次探针只代表该时点，不夸大为永久无泄漏。
- **记录位置**：`07. 独立 DNS 归属探针`，粘贴出口、resolver 和状态三段原始返回。
- **失败回滚**：执行共同 restore 并复查恢复后的 DNS 归属；探针失败本身不能用静态国家字段补齐。
