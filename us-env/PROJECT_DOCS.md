# UsEnv 纯净隔离助手 — 完整项目文档

> 本文档对应 `us-env` 当前实现版本，涵盖系统架构、核心模块、网络与环境隔离流程、节点纯净度优选、真实位置动态时区同步、托盘常驻机制及运维自测方法。

---

## 1. 项目定位与核心能力

**UsEnv 纯净隔离助手** 是一款面向 Windows 的零第三方重依赖本地环境隔离工具（标准库 + 可选 PyYAML + 原生 Win32 `ctypes`），设计目标与使用体验对标 FlClash 桌面端常驻软件：

1. **一键纯净隔离**：单次点击完成「清理残留状态 -> 优选纯净节点 -> 开启 Clash TUN -> 配置 Windows DoH 并阻断明文 53 端口 -> 启用物理网卡 Kill Switch -> 清理系统 DNS 缓存 -> 同步真实位置时区/文化/地区 -> 准备独立浏览器档案」。
2. **节点纯净度优选**：自动剔除订阅中的流量/到期/官网等伪节点，对 `原生/家宽/ISP/纯净` 节点加权，对 `0.1倍/共享/公益` 节点降权，并在状态面板展示出口 IP 纯净度（ISP / 数据中心 / 代理节点）。
3. **系统时区跟随节点真实位置**：不依赖节点名称猜测时区，而是在流量切入节点后反查真实出口 IP 的 GeoIP 时区，自动调整整个 Windows 的时区与地区配置；后台常驻时每 45 秒自动巡检出口变化并跟随同步。
4. **FlClash 式桌面托盘常驻**：
   - 点击窗口关闭按钮（`×`）自动最小化到右下角系统托盘，后台持续守护；
   - 本地单实例端口锁（`127.0.0.1:39471`），重复点击快捷方式直接唤醒已有窗口；
   - 桌面快捷方式一键以管理员权限无黑框直接拉起 GUI。

---

## 2. 整体架构与工作流程

### 2.1 一键纯净隔离流程

```mermaid
flowchart TD
    A["点击桌面快捷方式 / 一键纯净隔离"] --> B["管理员权限与残留状态预检"]
    B -->|已有残留快照| C["apply_clean: 先安全 restore 旧状态"]
    B -->|环境干净| D["加载并过滤美国节点 (剔除伪节点)"]
    C --> D
    D --> E["health.best: 并发测延迟 + 纯净度加权选优"]
    E --> F["保存系统原始快照 (时区/文化/地区/DNS/TUN/代理)"]
    F --> G["切换 Clash 节点 + 开启 TUN + dns-hijack"]
    G --> H["dns.apply: 配置 DoH + 防火墙阻断 TCP/UDP 53"]
    H --> I["启用 Kill Switch + Clear-DnsClientCache 清缓存"]
    I --> J["反查真实出口 IP 与 GeoIP 真实时区"]
    J --> K["Set-TimeZone 对齐真实出口时区 + 准备独立浏览器档案"]
    K --> L{"verify 全项校验通过?"}
    L -->|是| M["展示出口 IP / 归属地 / 时区 / 纯净度"]
    L -->|否| N["按快照自动回滚 DNS/防火墙/时区/代理"]
```

### 2.2 托盘常驻与后台时区守护

```mermaid
flowchart LR
    U["用户点击 × 关闭窗口"] --> H["hide_to_tray() 隐藏到系统托盘"]
    S["再次双击桌面快捷方式"] --> IPC["try_focus_existing() 连接 127.0.0.1:39471"]
    IPC --> W["SingleInstanceServer 唤醒已有窗口"]
    H --> T["每 45s 后台巡检出口 IP (_tick_auto_tz)"]
    T -->|出口 IP 或真实时区变化| Z["sync_timezone_to_exit() 自动同步 Windows 时区"]
    T -->|无变化| T
```

实现口径：仅当 `apply` / `apply_clean` 成功写入的隔离态标志存在时，后台才执行同步判断；仍保持“只有出口 IP 变化才判断”的省电语义，同一 IP 下仅真实时区变化不会单独触发，恢复成功或退出程序会清除标志，标志缺失或不可读时绝不修改系统时区。

---

## 3. 目录与模块说明

核心代码位于 `us-env/us_env/`：

| 模块 | 核心职责 | 关键接口 / 类 |
|---|---|---|
| `main.py` | CLI 与 GUI 统一入口，支持 `--gui`、`--selftest`、`--selftest-v03` | `main()` |
| `gui.py` | Tkinter 主界面、`Backend` 适配层、托盘联动与 45s 后台时区守护 | `Backend`, `App`, `selftest()`, `v03_selftest()` |
| `tray.py` | 零依赖 Win32 `ctypes` 系统托盘图标、右键菜单与单实例 TCP 唤醒 | `WindowsTray`, `SingleInstanceServer`, `try_focus_existing()` |
| `nodes.py` | 自动发现 Clash Verge / Meta / Hiddify 配置、解析节点、过滤伪节点与纯净度评分 | `discover_configs()`, `load_nodes()`, `is_noise_node()`, `node_purity_score()` |
| `health.py` | 并发 TCP 延迟探测、测速缓存、延迟 60% + 速度 40% + 纯净度加权排序 | `probe()`, `rank()`, `best()`, `score_breakdown()` |
| `apply.py` | 九步隔离编排、快照保存与失败回滚、`apply_clean`、真实出口反查与动态时区同步 | `apply()`, `apply_clean()`, `restore()`, `status()`, `sync_timezone_to_exit()` |
| `dns.py` | Windows 系统 DoH 配置、双栈 TCP/UDP 53 端口防火墙阻断与快照恢复 | `apply()`, `restore()`, `query_doh()` |
| `time_sync.py` | Windows 时区与 `w32time` NTP 同步（`time.nist.gov` 等）及状态回读恢复 | `apply()`, `restore()`, `status()` |
| `browser_profile.py` | 独立 Chrome / Edge 档案（隔离 `user-data-dir`、`en-US`、禁 WebRTC UDP 泄漏/定位）与一键启动 | `apply()`, `restore()`, `status()`, `launch()` |
| `diagnostics.py` | 统一只读环境诊断与阻塞项汇总（脱敏输出，不含节点密码/secret） | `doctor()` |

启动器与脚本位于 `us-env/`：

| 文件 | 用途 |
|---|---|
| `start-admin.bat` | UAC 自动提权并以 `pythonw.exe` 无黑框拉起 GUI（找不到 `pythonw.exe` 时回退 `start.bat`） |
| `start.bat` | 自动选择带 `tkinter` 的 Python 环境并启动 `python -m us_env.main --gui` |

---

## 4. 核心技术细节

### 4.1 节点纯净度筛选（`nodes.py` & `health.py`）
- **伪节点过滤**：`is_noise_node()` 自动过滤名称包含 `剩余流量`、`套餐到期`、`到期`、`官网`、`订阅`、`重置`、`客服`、`频道`、`TRAFFIC`、`EXPIRE`、`RESET` 的条目。
- **纯净度打分**：`node_purity_score(name)` 返回 `(score, label)`：
  - `原生/纯净`（95 分）：命中 `家宽`、`住宅`、`原生`、`ISP`、`双ISP`、`静态`、`纯净`、`独享`、`NATIVE`、`RESIDENTIAL`；
  - `常规`（70 分）：普通美国节点；
  - `低倍率/共享`（30 分）：命中 `0.1倍`、`0.2倍`、`0.3倍`、`0.5倍`、`0.1X`、`公益`、`免费`、`共享`。
- **出口 IP 纯净度**：`_ip_geo()` 与 `_geo_from_ipapi_com()` 解析 `hosting` / `proxy` / `isp` / `org`，在状态面板显示为 `较纯净/ISP`、`机房/数据中心` 或 `代理/VPN节点`。

### 4.2 时区跟随真实出口位置（`apply.py`）
- **不盲信节点名称**：严格顺序为切换节点、TUN、DoH/53 阻断、Kill Switch、`Clear-DnsClientCache`、真实 GeoIP，最后才设置地区；真实出口必须确认为 `US`，且必须取得可映射的 `timezone`，异常、非美国或时区缺失均失败回滚，绝不回退 `node.timezone`。
- **IANA → Windows 时区映射**：`_iana_to_windows_tz()` 优先查主表 `WINDOWS_TZ` 与扩展表 `_EXTRA_WINDOWS_TZ`，未命中时在 Windows 上通过 `.NET` `[System.TimeZoneInfo]::TryConvertIanaIdToWindowsId` 动态转换，并调用 `Set-TimeZone`、`Set-Culture -Name 'en-US'`、`Set-WinHomeLocation -GeoId 244`。

### 4.3 防泄漏与回滚安全边界
- **快照目录**：`%LOCALAPPDATA%\UsEnv\`（包含 `apply-state.json`、`dns-state.json`、`time-state.json`、`browser-profiles\`），仅保存非敏感配置（绝不写入节点密码、`secret`、`uuid`）。
- **原子回滚**：任一步骤或 `verify()` 失败时，自动先撤 DNS 核心，再尽力恢复 Kill Switch、原时区/文化/地区及 Clash 配置并回读；前面任一项失败不跳过后续安全撤销，最后始终尝试 `Clear-DnsClientCache`。清缓存或任一回读失败/UNKNOWN 都保留状态文件供再次恢复，只有全项成功才清理恢复点。手动 **“恢复”** 使用同一严格错误语义。

---

## 5. 安装、启动与日常使用

1. **前置条件**：
   - Windows 10 / 11，已安装 Clash Verge / Clash Meta / Clash / Hiddify 且订阅中有可用节点；
   - Python 3.10+（带 `tkinter`，默认已适配 `%USERPROFILE%\miniconda3\pythonw.exe`）。
2. **快捷启动**：
   - 直接双击桌面快捷方式 **`一键纯净隔离.lnk`**（或在 `us-env` 目录双击 `start-admin.bat`），在 UAC 弹窗点击 **“是”**。
3. **日常操作**：
   - 点击 **“一键纯净隔离”**：自动完成全系统网络防泄漏、纯净节点切换、时区跟随真实位置与独立浏览器档案准备。
   - 点击 **“启动隔离浏览器”**：以独立 `UsEnv-US` 档案打开 Chrome/Edge，与日常浏览器完全隔离。
   - 点击窗口右上角 **`×`**：程序最小化到系统托盘持续常驻，后台自动跟随节点真实位置更新时区；需要彻底退出时点击 **“退出程序”** 或在托盘右键选择 **“退出程序”**。
   - 使用完毕后点击 **“恢复”**：一键还原原有网络、DNS、防火墙与系统时区配置。

---

## 6. 离线自测与回归命令

所有模块均支持无副作用离线自测（强制 `dry-run`，不修改真实系统配置）：

```powershell
cd us-env
python -m us_env.nodes
python -m us_env.health
python -m us_env.apply --selftest
python -m us_env.dns --selftest
python -m us_env.time_sync --selftest
python -m us_env.browser_profile --selftest
python -m us_env.tray
python -m us_env.main --selftest-v03
python -m us_env.gui --selftest
python -m us_env.gui --selftest-v03-gui
```
