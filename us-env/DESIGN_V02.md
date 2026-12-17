# 一键美国环境 v0.2 设计：隔离升级与 DNS/IPv6 防泄漏核心

> 基线：`DESIGN_V01.md` §3.1 的 nodes / health / apply 契约保持不变，v0.1 七步流程本轮不改。
> 本轮范围：完成六项功能的架构与接口预留；只实现 `us_env/dns.py`，不接入现有 `apply.py`。
> 明确不做：GPS 伪造、浏览器/硬件指纹伪造、自动注册账号；不内置任何真实节点或凭据。

## 1. 目标与边界

v0.2 在“出口、时区、地区、DNS 一致且可恢复”之上增加六层隔离：Windows Sandbox、按应用分流、IPv6 DNS 防泄漏、加密 DNS + 明文 53 防火墙兜底、独立美国浏览器档案、美国 NTP 时间同步。

本轮 DNS 核心的可验证目标是：

1. Windows 11 使用支持 DoH 的系统 DnsClient 配置，将活动 IPv4 出口接口指向固定的 Cloudflare 公共 DoH 地址。
2. DoH 使用 `https://1.1.1.1/dns-query` 与 `https://1.0.0.1/dns-query`，IP URL 避免连接解析器前还要做一次普通 DNS；TLS 使用系统 CA 和 IP SAN 校验，不关闭证书验证。
3. 系统 DoH 项要求 `autoupgrade=yes`、`udpfallback=no`；UDP 失败不能悄悄退回明文。
4. Windows Firewall 新建独立规则组，阻断 IPv4 与 IPv6 的出站 TCP/UDP 远程 53 端口；DoH 的 TCP 443 不受影响。
5. 应用前保存活动接口 DNS 与目标 DoH 项原值；任一步失败都回滚。恢复时只删除自己的规则组，不碰其他防火墙规则。
6. 自测完全离线、dry-run，不宣称完成 Windows 真机或公网地理验证。

**地理口径**：Cloudflare 是美国运营方，但公共 anycast 地址的实际接入点/出口归属不能由代码静态保证。“美国运营方”不写成“已验证美国解析出口”。应用后仍须以现有状态页 EDNS 探针及至少一种独立 DNS 泄漏测试复核；不满足时应回滚或继续排查，不能谎报成功。

## 2. 模块划分与六项接口

接口均为 v0.2 契约草案。除 `dns.py` 外，其余只预留，不在本轮创建空壳实现或伪造状态。

### 2.1 Windows Sandbox 隔离（预留，第三轮）

```python
@dataclass SandboxSpec:
    name: str
    executable: str                 # 沙箱内允许启动的绝对路径
    mapped_folders: list[str]        # 默认空；只读挂载，不映射日常浏览器目录
    networking: bool = True

@dataclass SandboxReport:
    ok: bool; dry_run: bool; sandbox_id: str
    errors: list[str]; note: str

def preflight() -> dict              # Pro/Enterprise、虚拟化、Sandbox 功能状态
def apply(spec: SandboxSpec) -> SandboxReport
def restore(sandbox_id: str) -> SandboxReport  # 关闭并丢弃一次性状态
```

约束：不映射宿主机日常 cookies、历史、登录态；网络只能经已验证的代理路径。第二轮先接入 DNS 核心并做真机验收，第三轮再实现 Sandbox。

### 2.2 按应用分流（预留，第三轮）

```python
@dataclass AppRoute:
    executable: str                 # 绝对路径，先规范化再匹配
    policy: str                     # "us-proxy" | "direct" | "block"

@dataclass RouteReport:
    ok: bool; dry_run: bool; applied: list[AppRoute]
    errors: list[str]; note: str

def apply(routes: list[AppRoute]) -> RouteReport
def restore() -> RouteReport
def status() -> dict                 # 实际命中的程序、规则与未知项
```

约束：默认不全局劫持办公软件和打印机；路径不存在或规则未命中必须显示未知/失败。与 Sandbox 同轮实现，复用统一的快照和回滚事务。

### 2.3 IPv6 DNS 防泄漏（本轮，dns.py）

```python
IPV6_MODE = "block-ipv4-ipv6-tcp-udp-53"

# 与 DNS 核心共用下面 2.4 的 apply() / restore() 和 DnsReport。
```

取舍：选择**阻断 IPv6 DNS**，而不是把 IPv6 DNS 送入隧道，也不全局禁用 IPv6。原因是本轮只改独立 DNS 模块，尚无足够真机证据证明不同 Clash/mihomo 配置能稳定承载所有 IPv6 DNS；全局禁用 IPv6 又会破坏正常局域网。四条规则覆盖双栈 TCP/UDP 53，IPv6 非 DNS 流量保持原状。

边界：这不是“全部 IPv6 流量已进隧道”的声明。若后续产品要求禁止任何 IPv6 出口，应另立全局 IPv6 阻断任务并重新评估局域网影响。

### 2.4 加密 DNS + 防火墙兜底（本轮，dns.py）

```python
@dataclass(frozen=True) DohServer:
    address: str                    # 固定公共解析器 IPv4，不是代理节点
    template: str                   # HTTPS DoH endpoint
    operator: str                   # Cloudflare
    operator_country: str           # US；仅运营方注册地，不冒充实测出口国家

@dataclass DohResult:
    server: str; name: str; qtype: str
    ok: bool; rcode: int
    addresses: list[str]
    dry_run: bool; error: str

@dataclass DnsReport:
    ok: bool; dry_run: bool
    steps: list[str]; errors: list[str]
    doh_servers: list[str]; ipv6_mode: str; note: str

def query_doh(name="example.com", qtype="A", server=DOH_SERVERS[0],
              timeout=5.0, opener=None, message_id=None) -> DohResult
def apply() -> DnsReport             # snapshot → DoH 预检 → 配置 → 防火墙 → 验证
def restore() -> DnsReport           # 删除本模块规则，恢复接口 DNS 与 DoH 注册
```

`python -m us_env.dns` 另有离线自测入口。`query_doh` 的 `opener` / `message_id` 参数仅供受控测试注入，不是业务配置项。

真实模式要求：

- Windows 11、管理员权限、`Get-DnsClientDohServerAddress`、`Set-DnsClientServerAddress`、Firewall cmdlet 和 `netsh dns` 可用。
- 状态文件为 `%LOCALAPPDATA%/UsEnv/dns-state.json`，可用 `USENV_STATE_DIR` 改测试位置；只保存接口名、原 DNS/DoH 公共配置、版本和时间，不保存节点、secret、raw 或订阅。
- 已存在状态文件时拒绝覆盖；发现同名防火墙组却没有状态时拒绝接管，避免误删他人规则。
- 非 Windows 或 `USENV_DRY_RUN=1` 强制走内存后端。dry-run 跨进程恢复没有真实意义，因此明确报错，不伪装恢复成功。

### 2.5 美国专用浏览器档案（预留，第四轮）

```python
@dataclass BrowserProfile:
    browser: str                    # "edge" | "chrome"
    profile_name: str               # UsEnv-US
    language: str = "en-US"
    extensions: list[str] = field(default_factory=list)

@dataclass ProfileReport:
    ok: bool; dry_run: bool; profile_path: str
    errors: list[str]; note: str

def apply(profile: BrowserProfile) -> ProfileReport
def restore(profile_name: str) -> ProfileReport  # 默认停用，不擅自删用户数据
def status(profile_name: str) -> dict
```

约束：不复用日常档案的 cookies/cache/插件；删除浏览数据必须另行确认。界面语言和档案隔离不等于指纹伪装。

### 2.6 美国 NTP 时间同步（预留，第四轮）

```python
@dataclass TimeReport:
    ok: bool; dry_run: bool; ntp_server: str
    timezone: str; last_sync: str | None
    errors: list[str]; note: str

def apply(node: Node, ntp_server: str) -> TimeReport
def restore() -> TimeReport          # 恢复原 Windows Time 配置和时区
def status() -> TimeReport
```

约束：NTP 只校正时钟，时区继续使用 `Node.timezone` 的既有映射；同步失败不得把当前时间或成功率写成已验证。NTP 服务器域名在 DNS 核心已验证后解析，避免再次引入明文 DNS 泄漏。

## 3. 本轮 DNS/IPv6 核心执行细节

### 3.1 快照与事务顺序

1. 枚举带 IPv4 默认网关且状态为 Up 的接口，读取其 IPv4 DNS、DNS 来源（自动/手工）、两个目标地址的既有 DoH 注册和同名防火墙组状态。
2. 原子写入快照；两个固定 DoH 地址分别做真实查询预检，失败则不进入系统配置。
3. 注册/更新 DoH：`autoupgrade=yes`、`udpfallback=no`，再设置各活动接口 DNS。
4. 一次性建立独立防火墙组：IPv4 `0.0.0.0/0`、IPv6 `::/0`，各含 TCP/UDP 远程 53 的 Outbound Block。
5. 回读接口 DNS、DoH 模板和回退开关，确认四条 Block 规则存在，并执行一次系统 `Resolve-DnsName`。任何未知或失败均进入回滚。
6. 回滚/恢复：删除本模块规则组，逐接口恢复原 DNS 来源（原来自动获取就 Reset，原来手工指定才恢复原地址），恢复目标地址原有 DoH 项；原本没有则删除本轮新增项。恢复后再次回读 DNS 来源、手工地址、DoH 项和规则组，不能只凭命令退出码宣称恢复。
7. 只有回滚完整才清理状态文件；恢复失败保留快照供再次恢复和人工核对。

### 3.2 DoH 报文与安全

- 标准库构造 RFC 1035 DNS wire query，POST `application/dns-message`，仅接受 A/AAAA、匹配 ID、未截断且问题段匹配的响应。
- `message_id` 取值 0–65535，非法值抛 `DnsError`（`bool` 也视为非法）；opener 仅自测注入，任意第三方 opener 异常不在传输层转换承诺内。
- 解析压缩名称时检测越界、指针成环和长度上限；响应最大 64 KiB。
- TLS 使用 `ssl.create_default_context()`，没有 `CERT_NONE`、关闭主机名检查或自定义明文 HTTP 回退。
- 固定公共 DNS IP 不是代理节点凭据；日志不记录节点配置、secret 或订阅。

## 4. v0.1 apply 接入（第一轮不实施，第二轮离线编排已接线，真机验收待老大）

保持 `DESIGN_V01.md` §3.1 的 `apply(node) / restore() / status()` 签名与七步外部顺序：

- 第 2–3 步完成切节点和 TUN 后，第 4 步内部先执行 v0.1 的 TUN DNS 配置，再调用 `us_env.dns.apply()`。
- 第 4 步验证同时要求 TUN DNS、DoH、53 防火墙和独立 DNS 地理探针通过；任一失败沿用现有回滚。
- 总恢复流程先撤掉 DNS 核心新增规则与配置，再恢复 v0.1 DNS/TUN/节点，避免顺序错误造成短时断网或残留。
- 两个模块的状态文件分别保留，由总编排记录完成步骤；不能用“dns.apply 成功”替代出口国家、时区、TUN 和节点延迟验证。
- 真实启用前必须在 Windows 真机单独验证 `dns.py` 的 apply/restore、重启后恢复和与 Clash TUN 的兼容性；本轮 Linux dry-run 不构成该项验收。

## 5. 排期

| 轮次 | 内容 | 本轮状态 |
|---|---|---|
| 第一轮 | 六项架构、接口；DoH、双栈明文 53 阻断、快照/回滚、离线自测 | 本次交付 |
| 第二轮 | DNS 核心接入七步流程；Windows 真机验证 DNS 归属、TUN 兼容、故障恢复 | 离线接线与准备包已交付；Windows 只读预检已跑（NOT_ADMIN 如实记录，2026-12-18）；真机人工验收待老大 |
| 第三轮 | Windows Sandbox、按应用分流 | 接口预留 |
| 第四轮 | 独立浏览器档案、美国 NTP 同步 | 接口预留 |

## 6. 验收口径

- 本机可验收：Python 编译、DNS 编解码、DoH 假响应解析、dry-run 应用/恢复、故障回滚、v0.1 回归无 FAIL。
- dry-run 只能证明状态转换和断言，不能证明 Windows 命令实际执行、DoH 公网可达、防火墙生效或 IPv6 无泄漏。
- 老大 Windows 真机待验：管理员 apply/restore、断网/命令失败回滚、重启后恢复、Clash TUN 联调、TCP/UDP 53 实测、DoH 443 实测、独立 DNS 归属探针。
- 真机必须保存原始命令输出与时间；未知字段保持未知，不以静态公共 IP、运营方国家或 dry-run 结果替代。
