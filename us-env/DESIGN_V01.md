# 一键美国环境 v0.1 设计草案（Windows 原生，不用 Linux / 虚拟机）

> 立项：2026-12-17 凌晨，老大拍板。目标：明天 10:00 前交 v0.1 检查。
> 定位：一个 Windows 原生小应用，一点就把整台电脑切到干净的美国环境：出口 IP 是美国、
> 时区/地区跟着节点走、DNS 不泄漏；再点一下恢复原状。不是虚拟机，不是 Linux 封装，
> 不动他正常用电脑的方式。
> 仓库位置：`muse-work-hub` 的 `us-env/` 目录（Token 只授权了这一个仓库，新仓库推不上去）。

## 1. v0.1 要做什么（必须有）

| # | 功能 | 说明 |
|---|---|---|
| 1 | 节点读入 | 自动发现本机已装的 VPN 软件配置（优先 Clash Verge / Clash Meta，备用 Hiddify），读入节点列表，筛出美国节点。节点凭据只留在本机内存里，**绝不写进仓库**，仓库里只放假的示例配置。 |
| 2 | 健康检测 | 对每个美国节点测延迟（TCP/HTTP）+ 测速（小文件下载探针），打分排序，自动选最好的一条；支持手动"重新检测"。 |
| 3 | 一键美国 | 一点就执行：切到最优节点 → 开 TUN（全机流量走代理）→ DNS 防泄漏 → 时区切到节点所在美国时区 → 地区/ home location 切到美国 → 开启断网保护（VPN 断了就断网，不裸奔）。 |
| 4 | 一键恢复 | 再点一下恢复：时区/地区/DNS/TUN 全部回到操作前的样子，断网保护规则删除。所有改动可逆，操作前先记录原值。 |
| 5 | 验证页 | 应用后自动验证并显示：当前出口 IP、IP 归属地（国家/城市）、时区、DNS 是否泄漏、TUN 状态、节点延迟。全部是真查出来的，不编数字。 |
| 6 | 状态面板 | 一个窗口：节点列表（带延迟/速度）、当前最优节点、大按钮"一键美国"、"恢复"按钮、日志。 |

## 2. v0.1 明确不做（写清楚，免得误会）

- **不改 GPS 经纬度**：桌面 Windows 没有可改的 GPS；地理位置跟的是出口 IP（自动变），应用只改 Windows 默认位置为节点城市（有设置项才改，没有就如实标注"未改"）。
- **不保证任何平台"检测不出来"**：没有工具能保证某个具体平台一定不封号。本应用的目标是"一致、干净、无泄漏"（IP、时区、地区、DNS 四者一致），不是伪造指纹、不是改硬件信息、不是替他注册账号。
- **不自动切换节点**：v0.1 只在"应用"那一刻选最优；连续自动换节点是 v0.2 的事。
- **不自带节点**：节点全部来自他本机已有 VPN 软件的订阅/配置；应用不提供、不买卖、不内置任何服务器地址。
- **不做浏览器插件**：只管系统级环境；浏览器自己的 WebRTC 之类由浏览器设置管，状态页会提示检查。

## 3. 架构（分工不撞车，接口先定死）

```
us-env/
  DESIGN_V01.md          本文件
  README.md              用户说明（WorkBuddy 写）
  requirements.txt       唯一依赖：PyYAML（解析 Clash 配置）
  sample-config/         假的示例 Clash 配置（仅供开发自测，绝无真凭据）
  us_env/
    __init__.py
    nodes.py     节点发现与读入（豆包 A）
    health.py    延迟/测速/排序（豆包 A）
    apply.py     一键应用/恢复/验证（豆包 B）
    gui.py       Tkinter 界面（WorkBuddy，标准库，不引新依赖）
    main.py      入口：--gui / --status / --apply / --restore
```

### 3.1 模块接口（并行开工的契约，谁也不许私自改）

```python
# nodes.py
@dataclass Node:
    name: str            # 节点名（原样）
    server: str; port: int; protocol: str   # 直连信息（只放内存）
    region: str          # 如 "US-CA"（从节点名/配置里识别，识别不出写 "US"）
    timezone: str        # 如 "America/Los_Angeles"（按 region 映射，映射表放代码里）
    raw: dict            # 原始配置（只放内存）

def discover_configs() -> list[ConfigSource]   # 尝试已知路径，返回找到的配置源
def load_nodes(source) -> list[Node]           # 解析并筛出美国节点

# health.py
@dataclass ProbeResult:
    node: Node; latency_ms: float | None; speed_mbps: float | None; ok: bool
def probe(node) -> ProbeResult
def rank(nodes) -> list[ProbeResult]   # 按延迟 60% + 速度 40% 打分排序
def best(nodes) -> Node | None

# apply.py
@dataclass ApplyReport:
    node: Node; ip: str; geo: str; timezone: str; dns_leak: bool; tun: bool
def apply(node) -> ApplyReport     # 先记录原值，再改；任何一步失败就回滚已改的项
def restore() -> RestoreReport     # 按记录的原值恢复
def status() -> Status             # 当前 IP/归属地/时区/TUN/DNS（真查）
```

### 3.2 一键应用的具体步骤（apply.py 内部顺序）

1. 记录原值：当前时区、地区格式、home location、DNS 设置、TUN 状态。
2. 切节点：优先走 Clash Verge 的本地 REST API（从本机 Clash 配置里读端口与 secret）；API 不可用时，改写本机 Clash 配置的选中节点并重启核心（v0.1 只做到"能改配置+重启"，改不通就报错回滚，不硬来）。
3. 开 TUN（走 Clash 的 TUN 开关；需要管理员权限，没有就明确报错，不悄悄跳过）。
4. 设 DNS 为防泄漏模式（走 TUN 的 DNS；并做一次 DNS 泄漏检查）。
5. 设时区（PowerShell `Set-TimeZone`，按节点 timezone）、设地区格式与 home location 为美国。
6. 开断网保护：加一条防火墙规则（VPN 断开时阻止出站），恢复时删除。
7. 验证：查出口 IP 与归属地、查 DNS 泄漏、查时区，生成 ApplyReport；任何一项不符合就标出来，不谎报成功。

## 4. 任务拆分（本轮）

| 任务 | 给谁 | 内容 |
|---|---|---|
| `tasks/2026-12-17-doubao-usenv-engine.md` | 豆包（重） | nodes.py + health.py：节点发现/读入 + 延迟测速排序。先审本设计，有问题先提再开工。 |
| `tasks/2026-12-17-doubao-usenv-apply.md` | 豆包（重） | apply.py + main.py：应用/恢复/验证/断网保护。先审本设计，有问题先提再开工。 |
| `tasks/2026-12-17-workbuddy-usenv-gui.md` | WorkBuddy（轻） | gui.py（Tkinter）+ README.md 用户说明。按 §3.1 的接口写，先用假数据跑通界面。 |

并行规则：接口（§3.1）是契约，任何一方想改接口先在任务结果里写清楚、等 Muse 拍板；不要各改各的。

## 5. 验收标准（v0.1 交给老大检查前必须满足）

- 在开发机上用 `sample-config/` 的假配置跑通：节点列表能出来、排序有依据、一键应用与恢复的流程能走完（真改系统那几步在开发机上标为"dry-run"演练，不强行改开发机的系统设置）。
- `python -m us_env.main --status` 能输出真实的当前 IP/归属地/时区。
- 仓库里没有任何真凭据：配置、节点名、secret、订阅链接一律用假值；并跑一遍密钥模式扫描自查。
- 每个任务结果都要写：做了什么、怎么测的、哪些是实测、哪些是 dry-run、哪些还没验证。
- 老大在自己电脑上第一次运行时，应用要先做"发现"并如实报告：找到哪个 VPN 软件、读到几个美国节点、最优是哪条；找不到就告诉他怎么指认配置文件，不编节点。

## 6. 版本路线

- **v0.1（明天 10:00 前）**：上面 6 项，功能完整、隔离完整，先给老大检查。
- **v0.2（隔离升级，已定方向，老大 2026-12-17 凌晨认可）**：在 v0.1 的"一致干净无泄漏"之上再加六层隔离——
  1. **Windows 沙箱跑敏感应用**：Windows Sandbox（Win10/11 Pro 自带）里跑浏览器/抖音客户端，沙箱网络强制走美国节点；沙箱用完即焚，主机上的 cookies/历史/登录态一点不带进去，隔离最彻底，Windows 原生，不用 Linux。
  2. **应用级分流**：只有指定的应用走美国节点，其他应用（本地办公软件、打印机）走直连，减少暴露面。
  3. **IPv6 泄漏防护**：关掉或一起走隧道 IPv6——IPv6 是最常见的泄漏口，v0.1 没提。
  4. **DNS 全链路加密 + 防火墙兜底**：DNS 全部走加密 DNS（DoH/DoT），防火墙直接禁掉明文 53 端口出站，比单次 EDNS 探针更彻底。
  5. **独立浏览器档案**：单独一个"美国专用"浏览器档案（en-US、自己的 cookies、不用国内插件），和日常档案彻底分开，防止 cookies/缓存位置串味。
  6. **NTP 时间同步**：从美国 NTP 服务器对时，时钟和时区都跟节点地区一致。
- **v0.3**：多跳（流量过两个美国节点，单个节点看不到"是谁+去哪"，更难追踪，但会慢一点）+ 流量混淆（把代理流量伪装成普通 HTTPS，让深度包检测认不出这是代理流量）。
- **v0.4**：开机自启 + 托盘常驻、一键恢复快捷键。
- **v0.5–v1.0**：按老大检查反馈迭代，目标是"史诗级"：稳定、快、干净。
- **明确不做的**：GPS 伪造（桌面没 GPS 可改）、伪造硬件/浏览器指纹、替他注册账号。
