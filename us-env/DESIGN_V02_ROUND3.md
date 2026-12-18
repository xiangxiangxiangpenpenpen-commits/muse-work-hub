# v0.2 第三轮详设：Windows Sandbox、按应用分流与统一事务

> 状态：第三轮实现前的设计备料，不是功能已交付声明。
>
> 基线：`DESIGN_V02.md` §2.1/§2.2、既有七步 `apply.py`、DNS 核心及其状态契约。
>
> 本轮只定接口、状态、失败回滚与验收口径；不新增实现模块，不修改既有章节和已交付代码。

## 1. 目标、硬边界与成功语义

### 1.1 目标

1. 用 Windows Sandbox 提供一次性、默认不带入宿主个人数据的运行环境。
2. 用精确可执行文件路径配置 `us-proxy` / `direct` / `block`，不把未列出应用隐式切到代理。
3. Sandbox 与分流共用一个第三轮事务日志，任一步失败都能按所有权逆序回滚。
4. 所有状态均可区分“已配置”“实际命中”“无法确认”，不以静态规则代替实际验证。

### 1.2 硬边界

- Sandbox 来宾流量及 `us-proxy` 规则只能经**当前已验证的代理路径**；禁止静默直连回退。`direct` 是用户显式分流策略，不是 Sandbox 或代理失败时的兜底。
- 不映射宿主机日常 cookies、历史、登录态、浏览器配置目录或整个用户目录；映射目录默认空，允许项也只读。
- 第三轮不引入全局 `us-proxy` 规则，不修改现有 DNS 防火墙组，不接管办公、打印或其他用户既有规则。
- 本文件中的命令和动作均为未来实现/验收设计。任何真实功能启用、重启、沙箱启动、规则变更、apply/restore，仍只能由老大在 Windows 真机手动触发；离线自测不得写成真机通过。
- 查不到、权限不足、后端不支持、状态不适用或无法归因时，对应值必须是 `UNKNOWN` / `null`；不得猜测为成功。

### 1.3 两种成功不能混用

- **配置成功**：自有配置已写入并回读一致，报告可为 `ok=True`，但必须单独列出流量或来宾程序状态。
- **运行验证成功**：必须有实际进程、连接或来宾侧证据。没有流量、程序未启动或后端无法提供归因时，`match_state=UNKNOWN`；不能把 `ok=True` 解释为“已经实际命中”。

## 2. Windows Sandbox 接口定稿

### 2.1 `SandboxSpec`

| 字段 | 类型/默认 | 定稿语义与校验 |
|---|---|---|
| `name` | `str`，必填 | 仅作为会话显示名和日志标签； trim 后 1–64 字符，只允许字母、数字、`-`、`_`。它不是定位进程的凭据，真正关联使用事务 ID。重复名称不拒绝，但同时只允许一个真实第三轮事务。 |
| `executable` | `str`，必填 | **沙箱来宾内**允许启动的绝对路径，不是宿主机路径。拒绝相对路径、环境变量、UNC、参数串和 shell 元字符；通过 XML 安全序列化放入 `LogonCommand`，不拼接 `cmd /c`。宿主无法观察来宾结果时只报 `guest_executable_state=UNKNOWN`。 |
| `mapped_folders` | `list[str]`，默认 `[]` | 宿主机绝对目录列表，规范化、解析链接后去重；每项必须真实存在且为目录。全部强制 `ReadOnly=true`。拒绝整个用户目录、桌面/文档等通用个人目录、浏览器数据目录、Windows/Program Files 目录及任何cookies/历史/登录态路径。任一项不合格则整个 apply 在改动前失败。 |
| `networking` | `bool`，默认 `True` | `False` 明确生成禁用网络配置。`True` 只是“申请联网”，不是放行依据；启动前和启动后都必须验证代理路径及无直连回退，否则失败并回收会话，不得自动改成禁用网络后宣称按原请求成功。 |

额外规则：规格不可序列化 secret、节点 raw、订阅或登录态；`bool` 以外的 truthy 值不当作布尔值接受。

### 2.2 `SandboxReport`

| 字段 | 定稿语义 |
|---|---|
| `ok` | 仅表示本次 apply/restore 的可验证生命周期目标完成。apply 时必须满足预检、事务落盘、配置回读、进程身份和所申请网络路径；不代表来宾业务程序运行成功。restore 时必须完成归属进程关闭、一次性会话清理和自有文件清理。 |
| `dry_run` | 是否使用内存后端。真实 Windows 执行为 `False`；非 Windows 或 `USENV_DRY_RUN=1` 为 `True`。 |
| `sandbox_id` | 真实启动后为第三轮事务生成的随机 ID，并绑定宿主 PID、进程 StartTime 与映像路径；未启动时为空字符串。dry-run 使用明确带 `dry-run-` 前缀的内存 ID，不能用于跨进程恢复。 |
| `errors` | 稳定错误码加不含凭据的摘要；失败时至少一项。路径或命令错误不得回显完整敏感配置。 |
| `note` | 结构化说明至少含 `phase`、`guest_executable_state`、`network_state`、`rollback_state`。未知项写 `UNKNOWN`，不得留空让人误以为通过。 |

### 2.3 `preflight() -> dict`

返回字段固定为：

| 字段 | 取值 |
|---|---|
| `ok` / `dry_run` | 总体是否满足真实启动条件 / 是否演练。`dry_run=True` 不得据此声称真实能力通过。 |
| `os_edition` / `build_number` / `os_architecture` | 读到的字符串或 `null`。第三轮仅接受 Windows 11 Pro / Enterprise；其它版本明确 `UNSUPPORTED_EDITION`。 |
| `is_admin` | `True` / `False` / `null`。功能查询或后续事务需要管理员权限；无法确认不是通过。 |
| `virtualization` / `slat` | `True` / `False` / `null`，同时保留判断依据，不把 hypervisor 已运行误算成固件开关。 |
| `sandbox_feature` | `Enabled` / `Disabled` / `UNKNOWN`。 |
| `sandbox_executable` | 实际解析到的 `WindowsSandbox.exe` 路径或 `null`。 |
| `proxy_path` | `VERIFIED` / `INVALID` / `UNKNOWN`。仅对 `networking=True` 是硬性闸门。 |
| `checked_at` / `errors` | UTC 时间 / 稳定错误码列表。 |

只读检测命令设计如下；命令不存在、超时、输出解析失败或权限不足均保留对应字段为 `null` / `UNKNOWN`：

```powershell
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, OperatingSystemSKU, BuildNumber, OSArchitecture
Get-CimInstance Win32_Processor |
  Select-Object VirtualizationFirmwareEnabled, SecondLevelAddressTranslationExtensions
Get-CimInstance Win32_ComputerSystem | Select-Object HypervisorPresent
Get-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM |
  Select-Object FeatureName, State
Get-Command WindowsSandbox.exe -ErrorAction SilentlyContinue |
  Select-Object -ExpandProperty Source
```

判定顺序：

1. 非 Windows 或非支持版本：`ok=False`，不尝试后续修改。
2. SLAT 不为真时虚拟化判为 `False`；查询不到为 `null`。SLAT 为真且固件虚拟化已开启，或 Hypervisor 已运行时，虚拟化才可判为 `True`；两类证据冲突时取 `UNKNOWN`，要求人工复核。
3. Sandbox 功能不是 `Enabled`，返回 `SANDBOX_FEATURE_DISABLED`；可执行文件不存在或路径无法解析，返回 `SANDBOX_EXECUTABLE_UNKNOWN`。
4. 功能未启用时只能提示老大手动执行以下准备命令，apply 不自动启用、不自动重启：

```powershell
Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All -NoRestart
```

若返回需要重启，状态保持 `RESTART_REQUIRED`；老大重启后重新 preflight，旧结果不能复用。

### 2.4 `.wsb` 生成策略

1. 每个事务只在 `%LOCALAPPDATA%\UsEnv\round3\<transaction-id>\session.wsb` 生成新文件，先写临时文件、XML 解析回读、计算 SHA-256，再原子改名；不覆盖已有会话。
2. XML 使用安全序列化，所有路径按 XML 文本转义。禁止把用户输入拼成 PowerShell、cmd 或额外 LogonCommand 参数。
3. 固定安全项：`PrinterRedirection=Disable`、`ClipboardRedirection=Disable`。`networking=False` 时 `Networking=Disable`；`True` 也只有在代理闸门通过后才生成/启动联网会话。
4. `mapped_folders=[]` 时省略整个 `MappedFolders` 节点；否则逐项写 `HostFolder` 和 `ReadOnly=true`，不提供可写映射选项。
5. `LogonCommand` 只包含定稿后的来宾绝对 `executable`。宿主收到启动请求不等于来宾执行成功，来宾状态没有证据时保持 `UNKNOWN`。
6. 启动前再次核对文件哈希，防止生成后被替换。成功 restore 后删除自有 `.wsb` 和空会话目录；删除失败则报告未完成并保留事务日志，不触碰映射目录内容。

示意配置仅表达节点关系，不是可直接用于真实环境的模板：

```xml
<Configuration>
  <Networking>Disable</Networking>
  <PrinterRedirection>Disable</PrinterRedirection>
  <ClipboardRedirection>Disable</ClipboardRedirection>
  <MappedFolders>
    <MappedFolder>
      <HostFolder>只读、经白名单校验的绝对目录</HostFolder>
      <ReadOnly>true</ReadOnly>
    </MappedFolder>
  </MappedFolders>
  <LogonCommand>
    <Command>来宾内的单个绝对可执行文件路径</Command>
  </LogonCommand>
</Configuration>
```

## 3. Sandbox apply / restore 生命周期

### 3.1 `apply(spec)`

1. 获取第三轮事务锁；已有活动事务时拒绝并发，不接管他人 Sandbox。
2. 完整校验 `SandboxSpec` 并执行 preflight。此时失败不得产生 `.wsb`、进程或规则变化。
3. 创建统一事务并写入 `prepared`，记录规格摘要、映射目录规范化值、预检结果和代理验证代次；不得记录 secret。
4. 生成并回读 `.wsb`，记录哈希后推进到 `artifact_ready`。此步失败只需清理自有临时文件。
5. `networking=True` 时重新确认代理路径和断网保护仍有效，避免预检后的时间差；无效则失败并回滚。
6. 通过 `WindowsSandbox.exe` 启动该 `.wsb`，取得宿主进程对象；记录 PID、StartTime、映像路径与 `sandbox_id` 后推进到 `started`。禁止用窗口标题模糊查找并结束进程。
7. 回读进程身份和网络路径。联网状态无法归因、发现直连回退或进程已异常退出时，`ok=False`，立即按统一事务关闭会话并清理。
8. 宿主启动与必需网络验证完成后才可 `ok=True`；`note` 仍须独立标出来宾 executable 的实际状态，未观察即 `UNKNOWN`。

### 3.2 `restore(sandbox_id)`

1. 从统一事务按随机 ID 查找会话。ID 不存在、状态损坏或归属不符时失败，不扫描并关闭所有 Sandbox。
2. 校验 PID、StartTime 和映像路径三者一致，先请求正常关闭并等待；超时后也只能结束已核验身份的同一进程。任一项无法确认时返回 `UNKNOWN` / 失败并保留日志。
3. 若进程已不存在，结合事务中的启动身份和当前系统代次判断是否已关闭；宿主机重启后可视为旧来宾会话已终止，但仍需清理自有文件。无法判断则不得直接清理状态。
4. 进程关闭即由 Windows Sandbox 丢弃来宾一次性系统状态；只读映射不写回宿主。这里不承诺对宿主机做安全擦除，也不删除任何映射源目录。
5. 删除自有 `.wsb`、空会话目录和活动事务。只有回读确认这些步骤完成才 `ok=True`；否则保留恢复点供重试。

## 4. 按应用分流接口与规则面

### 4.1 `AppRoute`

| 字段 | 定稿语义 |
|---|---|
| `executable` | 宿主机单个可执行文件绝对路径。使用完整路径规范化、大小写折叠和最终路径解析后匹配，并记录文件身份；不能按 basename 模糊匹配。路径不存在、不是文件、访问被拒绝或身份无法确认时，该规则显示 `UNKNOWN_PATH`，整个 apply 在改动前失败。 |
| `policy` | 严格为 `us-proxy`、`direct`、`block`。分别表示经当前已验证代理、明确直连、明确阻断；其它值拒绝。 |

同一规范化路径重复且策略不同属于冲突，直接失败；相同规则重复也不静默去重后宣称新增。`us-proxy` 需要代理路径及断网保护均有效，`direct` / `block` 不借用代理验证结果包装成功。

### 4.2 `RouteReport`

- `ok`：所有 caller 规则已安装并回读一致，且必要的应用探针没有失败；不表示每条规则已有真实流量。
- `dry_run`：是否仅在内存后端演练。
- `applied`：实际安装并回读的 caller `AppRoute` 列表；失败回滚后不得继续把已撤项列在其中。自动办公/打印 DIRECT 保护项单独在 `note` 计数，不冒充 caller 输入。
- `errors`：路径、冲突、能力、写入、回读、命中和回滚错误码。
- `note`：至少含 `transaction_id`、`actual_match_summary`、`implicit_direct_count`、`rollback_state`。没有流量时写 `match_state=UNKNOWN`。

### 4.3 后端能力与写入方式

1. 首选复用当前 mihomo/Clash 的**精确进程路径**能力，但必须先实测当前核心支持规则写入、配置回读、连接/命中查询和按所有权撤销。只支持进程名而不支持完整路径时，不降级成 basename 匹配。
2. 自有规则带事务派生的所有权标识，放在独立规则块；不覆盖既有同路径规则，不修改其它规则顺序。发现更早的广义规则会截获目标流量时，标记 `RULE_SHADOWED` 并失败，不擅自搬动用户规则。
3. 优先使用可事务化、可回读的本地规则接口。若当前后端必须改写含节点凭据的配置、无法无 secret 快照，或不能精确撤销，则返回 `BACKEND_UNSUPPORTED`，第三轮不实施该写入。
4. 不重写全局默认策略，不新增全局代理，不改 SMB、IPP、LPD、TCP/UDP 53 或打印机防火墙规则。需要重载核心时也必须能回读同一代配置；重载失败按事务恢复原配置代次，恢复失败保留日志。
5. `us-proxy` 规则不配置 direct fallback；代理失效时只能由既有断网保护或等效阻断生效。无法证明该覆盖关系时，预检失败。

### 4.4 办公软件与打印机保护

现有 v0.1 可能已启用全局 TUN，因此“第三轮没有新增全局规则”不足以证明办公和打印未被代理。第三轮采用以下落实口径：

1. 默认只为 caller 明确列出的路径增加策略，不把 Office、打印后台服务或所有应用批量加入 `us-proxy`。
2. 检测到既有全局代理/TUN 时，必须验证常见 Office 可执行文件、`spoolsv.exe`、`PrintIsolationHost.exe` 和打印过滤管线进程的 DIRECT 绕过能力。缺少必要绕过项时，由同一事务添加自有的精确 DIRECT 保护项并纳入回滚。
3. 未安装的受保护程序记录为 `path=null`、`state=UNKNOWN`、`reason=NOT_INSTALLED`，不伪造规则；已安装但路径或系统服务进程无法准确归因时，保护验证为 `UNKNOWN`，在全局代理场景下拒绝继续 apply。
4. 第三轮版本拒绝 caller 对上述打印系统进程设置 `us-proxy` / `block`；如未来确需覆盖，必须另增显式确认契约并重新评审。USB 打印不作联网成功声明，网络打印须由实际打印/连接证据验证。
5. 如果后端无法证明 DIRECT 规则确实绕过当前 TUN/全局代理，则返回 `PROTECTED_APP_BYPASS_UNKNOWN`，不宣称“办公软件与打印机未受影响”。

### 4.5 `apply(routes)`、`restore()`、`status()`

**apply**：规范化与全量预检 → 快照后端规则代次和冲突面 → 写入统一事务 → 安装自有 DIRECT 保护项（如需）→ 安装 caller 规则 → 回读规则顺序、策略与后端代次 → 按需做显式连接探针。任一步失败按逆序撤销，不能只恢复最后一步。

**restore**：只根据事务所有权删除本轮规则和保护项。若检测到外部规则变化，不恢复整份旧配置覆盖他人成果；能安全摘除自有项则继续，否则失败并保留状态。回读无自有残留、后端配置可用后才清理活动事务。

**status** 返回：

| 字段 | 含义 |
|---|---|
| `configured_rules` | 当前回读到的 caller 与 implicit 规则，含规范化路径、策略、所有权和配置代次。 |
| `match_state` | 每条规则分别为 `HIT` / `NOT_HIT` / `UNKNOWN`。后端可查且显式探针完成但未命中可为 `NOT_HIT`；无流量、进程未启动、计数器不可用或归因不足一律 `UNKNOWN`。 |
| `observed_process` / `observed_at` | 实际观察到的规范化进程路径和 UTC 时间；未观察为 `null`，不能由“规则存在”反推。 |
| `proxy_path` / `protected_bypass` | 当前代理及办公/打印保护的实际状态；失效或不可确认时不得沿用 apply 时的历史 PASS。 |
| `unknowns` / `errors` | 所有未知项与失败原因。 |

`status()` 只读，不在查询时偷偷修改配置或自动恢复。

## 5. 统一快照 / 回滚事务

### 5.1 状态文件关系与隔离理由

| 文件 | 所有者与用途 | 第三轮关系 |
|---|---|---|
| `%LOCALAPPDATA%\UsEnv\apply-state.json` | 既有七步编排，保存节点选择、TUN/DNS、地区等 v0.1 快照 | 只读引用当前验证代次和必要状态，不写入、不合并；第三轮失败不擅自恢复一个原本就存在且有效的 v0.1 会话。 |
| `%LOCALAPPDATA%\UsEnv\dns-state.json` | DNS 核心接口 DNS、既有 DoH 和规则组快照 | 只读用于确认防泄漏前提，不写 DNS 字段、不删除其规则组；DNS 恢复仍由 DNS 核心负责。 |
| `%LOCALAPPDATA%\UsEnv\round3-state.json` | 第三轮唯一活动事务：Sandbox 与按应用分流的共享快照、步骤和撤销栈 | 新增并隔离，避免生命周期不同造成互相覆盖或误删。`USENV_STATE_DIR` 仅用于测试重定向根目录。 |
| `%LOCALAPPDATA%\UsEnv\round3\` | 每事务 `.wsb`、哈希和临时文件 | 不含节点 raw/secret/订阅，成功恢复后清理自有制品。 |

隔离不代表重复执行 DNS 或七步 apply。第三轮只读取其验证结果；真实全流程的未来顺序为“七步与 DNS 已验证 → 分流 → Sandbox”，反向为“关闭 Sandbox → 撤分流 → 按需由既有所有者恢复 DNS / v0.1”。

### 5.2 事务内容

`round3-state.json` 使用严格 `schema_version`，至少包含：

- `transaction_id`、`created_at` / `updated_at`、`mode=real|dry-run`、`status`、`current_step`、`completed_steps`、`undo_stack`。
- `preflight`：版本、虚拟化、Sandbox 功能、代理代次和 UNKNOWN 项；不存命令行 secret。
- `sandbox`：规格摘要、只读映射规范路径、`.wsb` 路径与 SHA-256、PID、StartTime、映像路径；未启动字段为 `null`。
- `routes`：原规则代次、必要的非 secret 原规则/顺序快照、规范化路径与文件身份、自有规则 ID、implicit DIRECT 项、回读和命中状态。
- `errors` / `rollback_errors`：稳定错误码和时间； UNKNOWN 不用空字符串掩盖。

状态写入沿用“同目录临时文件 → flush/fsync → 原子替换”，并加模式/字段白名单校验。目录仅当前用户可访问；日志和状态均拒绝 `raw`、`secret`、`password`、订阅和完整节点配置。

### 5.3 锁与中断点恢复

1. 真实模式使用 Windows 本地命名互斥体 `Local\UsEnv.Round3.Transaction`，防止不同进程并发 apply/restore；锁获取失败直接返回冲突，不写第二份状态。
2. 每个真实修改都按“先写 `before` → 执行 → 回读 → 写 `after`”推进。崩溃后存在 `before` 而没有 `after` 的步骤一律视为**结果未知**，先回读实际状态，再决定撤销，不假定未执行。
3. 下次 apply/restore 发现活动状态时，先完成恢复或明确失败，禁止另起事务。所有回滚按 `undo_stack` 逆序：Sandbox 进程 → Sandbox 制品 → caller 路由 → implicit DIRECT 保护项 → 事务文件。
4. 撤销前核对所有权和当前值；发现外部变更时只处理可证明属于本事务的部分。无法安全区分就保留状态并报告人工核对，不覆盖新值。
5. 回滚完整才清理活动状态；任一回滚失败、回读 UNKNOWN 或进程身份不符都保留恢复点。重启不会把 UNKNOWN 自动变成成功。

### 5.4 同轮组合与故障中断点

| 中断点 | 必须动作 |
|---|---|
| 预检/路径校验失败 | 不做真实修改；仅返回错误和 UNKNOWN。 |
| 状态文件写入失败 | 不进入任何系统变更；清理临时文件。 |
| `.wsb` 已生成、Sandbox 未启动 | 删除自有制品；若调用方路由已安装则先撤路由，再清理。 |
| Sandbox 启动结果未知 | 按事务身份回读；能确认则关闭，不能确认则保留日志并阻断新事务。 |
| 分流写入一部分失败 | 撤除已写 caller 项及本轮保护项，回读后端原代次；不得只报告失败而留下半套规则。 |
| 核心重载/回读失败 | 恢复原配置代次；恢复 UNKNOWN 时保留状态和原规则快照。 |
| 代理验证在启动后失效 | `us-proxy` 不得直连回退；关闭 Sandbox 并撤本轮路由，失败则保留恢复点。 |
| restore 任一步失败 | 停止宣称完成，保留剩余撤销栈，允许再次 restore。 |

## 6. dry-run 与 UNKNOWN 口径

- 非 Windows 或 `USENV_DRY_RUN=1` 使用纯内存后端：校验输入、生成内存中的配置模型、记录状态转换并模拟故障；不写真实 `.wsb`、不启动进程、不重载核心、不写三个真实状态文件。
- dry-run 的 `sandbox_id` 必须带 `dry-run-` 前缀；apply/restore 仅同一进程有效，跨进程恢复明确失败。
- dry-run 的 `ok=True` 只表示模型断言通过，`match_state`、真实虚拟化、真实代理、实际办公/打印绕过仍为 `UNKNOWN` 或 `null`。
- `status()` 无数据时返回空列表加 UNKNOWN，不返回编造的进程、命中次数、出口国家或打印结果。
- 静态预检、XML 解析、规则文本存在、Linux 自测均不能替代 Windows 真机启动、来宾网络、进程命中或打印验证。

## 7. 后续真机验收设计（本轮不执行）

以下项目均须由老大手动执行并保存原始输出、UTC 时间和状态文件；任一 UNKNOWN 不进入 PASS：

1. Pro/Enterprise、虚拟化关闭/查询失败、Sandbox 功能禁用、重启后恢复等 preflight 分支。
2. 空映射、只读映射、拒绝日常浏览器目录；来宾关闭后一次性状态丢弃且宿主映射源不变。
3. `networking=False` 无网络；`True` 时来宾出口确属已验证代理，代理停止后无直连回退。
4. 三种策略的精确路径命中、未命中/无流量 UNKNOWN、路径不存在失败、basename 同名程序不误命中。
5. 全局 TUN 场景下 Office 与网络打印的 DIRECT 实际验证；后端无法归因时确认拒绝 apply。
6. 在每个中断点故障注入并重启进程，验证只回滚自有改动、状态可续恢复、无并发第二事务。
7. dry-run 与真实状态目录隔离，跨进程 dry-run restore 明确失败。

## 8. 本轮设计结论

接口保持 `DESIGN_V02.md` 原契约，不新增实现字段。新增的关键定稿是：**联网默认值不绕过代理闸门、配置成功不等于实际命中、办公/打印在既有全局 TUN 下必须另证 DIRECT、第三轮使用独立统一事务而不混写既有状态**。

现有约束未发现必须改写的自相矛盾；但 v0.1 全局 TUN 与按应用分流之间存在上述实际衔接风险。第三轮实现若无法取得后端进程路径和真实命中能力，应交付 UNSUPPORTED / UNKNOWN，而不是改成全局劫持或伪造验证。
