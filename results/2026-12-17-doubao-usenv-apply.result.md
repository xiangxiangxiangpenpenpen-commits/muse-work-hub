# 一键美国环境：应用引擎交付结果

## 设计审查（开工前结论）

1. `Node.timezone` 是 IANA 名称，Windows `Set-TimeZone` 使用 Windows ID。实现层增加固定映射（洛杉矶/凤凰城/丹佛/芝加哥/纽约/印第安纳波利斯），未知时区在修改系统前失败，不猜测。
2. 设计未展开 `Status` 的完整字段。保留 GUI 已依赖的 `ip / geo / timezone / tun / dns_leak`，另加 `ok / country_code / dns / latency_ms / errors / note`；`ApplyReport`、`RestoreReport` 原字段不改。检测不到时使用 `None` 或“未知”，不填假成功。
3. “VPN 断开阻止全部出站”若直接加全局 Block，会把代理核心、DHCP 和远程维护也断掉。实现采用独立防火墙组：先放行代理核心和 DHCP，只阻断应用前记录的物理出口，TUN 接口不在阻断列表；任一规则失败立即删除整组。首次真机验证必须在本机控制台进行，不建议通过远程桌面。
4. 真实恢复需要跨进程原值，但 secret/订阅/raw 不能落盘。状态写入用户本机 `%LOCALAPPDATA%\UsEnv\apply-state.json`（可用 `USENV_STATE_DIR` 改到临时目录），递归检查疑似 secret/password/token/uuid/raw 及带认证/query 的 URL；疑似敏感状态宁可拒绝应用也不写入。

以上均有安全实现路径，没有私改 §3.1 函数签名，无需等待额外设计拍板。

## 实现

- `us-env/us_env/apply.py`
  - `apply(node)`：记录原值 → 切节点 → TUN → 防泄漏 DNS → 时区/地区/home location → 断网保护 → 真实验证，共七步。
  - Clash 回环 REST API 优先；API 不可用时走本机 YAML 配置原子改写，捕获原核心启动命令（仅内存）后重启核心；仍失败则回滚。
  - Windows 管理员权限在真实后端启动时强制检查；非 Windows 或 `USENV_DRY_RUN=1` 自动 dry-run。
  - 任一 action 或验证失败都回滚；回滚不完整会保留状态文件并明确报错，不删除恢复线索。
  - `restore()`：先删断网保护，再恢复时区/地区/home location、DNS、TUN、原节点选择。文件恢复与 API 运行时恢复分别检查，避免“文件回了、运行时没回”。
  - `status()`：真实只读查询出口 IP、归属地、系统时区、TUN 和 DNS；DNS 泄漏采用单次 EDNS 探针，未知就标未知，不能视作全面泄漏审计。
  - 真实 apply 只有出口国家为 US、时区一致、DNS 检查为无泄漏、TUN 确认开启且延迟实测可用才返回成功。
- `us-env/us_env/main.py`
  - 接通 `--status / --apply / --restore / --gui / --selftest`，支持 `--dry-run`。
  - 真实 apply 自动发现美国节点并启用真实健康排序；没有可用实测节点时拒绝随便选一条。
  - dry-run 没有本机配置时明确使用 `sample-config` 假节点，不冒充本机发现或最优节点。
  - 报告 JSON 只输出节点名/地区/时区；即使 `Node.raw` 中有 secret/password/uuid/server，也不会被序列化打印。
- GUI 兼容：真实 Windows 导入 apply 时会打开 health 的真实探测，修复 GUI 先导入 health 导致 `best()` 永远为 None 的模式衔接；dry-run 不受影响。

## 本机实测证据

| 命令 | 实测结果 | 性质 |
|---|---|---|
| `PYTHONDONTWRITEBYTECODE=1 python3 -m us_env.apply` | **5/5 OK**：七步、恢复、中途失败回滚、未知时区、凭据序列化 | dry-run，无系统修改 |
| `python3 -m us_env.main --apply --dry-run` | 退出 0；假配置发现 3 个假节点；七步完整；`dry_run=true` | dry-run，无真实最优/IP 声称 |
| `python3 -m us_env.main --status` | 退出 0；真实返回 `country_code=CN`、`geo` 非空、`timezone=PRC`、`dns_leak=false`、`tun=false`、`ok=true` | 真实只读查询；未应用美国环境，CN 是正确结果 |
| `python3 tools/verify_v01.py` | **PASS 7 / SKIP 0 / FAIL 0** | 含契约 3/3、真实 main --status、GUI DEMO 6/6、密钥扫描 |
| `python3 -m us_env.nodes --selftest` | **4/4** | WorkBuddy 节点模块回归 |
| `python3 -m us_env.health --selftest` | **4/4** | dry-run 不编延迟/速度 |

完整输出保存在开发机临时文件 `/tmp/usenv-apply-selftest.txt`、`/tmp/usenv-main-dryrun.txt`、`/tmp/usenv-main-status.txt`、`/tmp/usenv-verify-after-apply.txt`。结果文件不记录实际出口 IP，避免把网络位置信息提交进仓库。

## 尚未真机验证 / 用户 Windows 验收方式

以下是**代码实现 + dry-run 已验证，但 Windows 真机未执行**，不能当作真实美国环境已验收：

- 管理员检查、`Set-TimeZone / Set-Culture / Set-WinHomeLocation`。
- 实际 Clash Verge/mihomo REST 切节点、API 不可用时的文件改写和核心重启。
- TUN、Clash DNS/fake-ip/dns-hijack、EDNS 泄漏检查在目标节点下的结果。
- 物理出口防火墙阻断、核心/DHCP 放行、断网行为和完整恢复。
- 美国出口 IP、节点延迟、US 时区一致性与故障回滚的端到端结果。

建议首次验证步骤：

1. 在**本机控制台**用管理员终端操作，导出/备份本机 Clash 配置；不要在远程桌面会话里首次试验防火墙。
2. 先运行 `python -m us_env.main --status`，确认真实查询可用。
3. 运行 `python -m us_env.main --apply`。成功报告应同时看到 `ok=true`、`geo` 为美国、`dns_leak=false`、`tun=true`、`latency_ms` 为实测数字。
4. 打开浏览器确认美国出口，再断开代理核心测试非 VPN 物理出口是否被阻断；恢复核心后运行 `python -m us_env.main --restore`，复查原时区、地区、DNS、节点与网络。
5. 若出现“回滚未完全成功”，保留 `%LOCALAPPDATA%\UsEnv\apply-state.json` 供排查；管理员 PowerShell 可先执行 `Remove-NetFirewallRule -Group 'UsEnv_v0.1_KillSwitch'` 删除本工具防火墙组，再按备份恢复 Clash。

真实订阅、节点地址和 secret 不需要也不应发给评审或提交仓库。

## 技术建议（给 Muse / WorkBuddy 独立评审）

- 将 `python3 -m us_env.apply` 纳入后续验收清单：现有 `verify_v01.py` 已验证契约和真实状态，但故障注入回滚由 apply 自测覆盖。
- Windows 联调优先覆盖两条独立路径：① 全程 API；② 停用 API 后配置改写/重启。恢复也必须分别验证运行时和文件，不只 diff 配置。
- 断网保护建议增加 GUI 二次确认和“本机控制台/远程会话”提示；远程办公场景需要单独设计管理通道白名单，不能直接沿用默认阻断策略。
