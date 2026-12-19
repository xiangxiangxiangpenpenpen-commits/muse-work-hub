**VERDICT: PASS** · 总分 38 / 40 · 评审：WorkBuddy（独立评审）

# 独立评审：家庭版一键完全隔离设计（DESIGN_V04）

## 独立评审

评审人：第三方
评审对象：`us-env/DESIGN_V04_HOME_ISOLATION.md`（21d950e，豆包 02:49 落地）
对照任务：`tasks/2026-12-20-workbuddy-home-isolation-design-review.md`（Muse 01:25 派）
评审性质：**纯设计评审，未改产品代码、未做真实一键切换、未安装任何软件**；结论不代表系统已可用。

### 1. 家庭版能跑（任务第 1 项）

**我亲自查了官方 Sandboxie FAQ**（`https://sandboxie-plus.github.io/sandboxie-docs/Content/FrequentlyAskedQuestions/`），不是照抄设计自述：

- 官方原文："Sandboxie works on … **Windows 10 32/64 (Modern Apps not supported); Windows 11 64 (Modern Apps not supported)**" — 列的是 Windows 11 64 位，**没有要求 Pro/Enterprise，也没有依赖 Windows Sandbox 或 Hyper-V**。设计 §5.1"不复用 Windows Sandbox 的 Pro/Enterprise 闸门"、§0.2 排除 A 路线，与官方技术要求一致。✅
- 官方支持浏览器含 "Microsoft Edge (Chromium)" 与 "Google Chrome"，且 "32 & 64 bit supported"；设计 §5.1 固定桌面 Chrome/Edge、明确 Modern/UWP 不在此版范围，与官方 "Modern Apps not supported" 一致。✅
- 官方定位是应用级："Sandboxie does not require a reboot because it sandboxes access to files, rather than to the disk as a whole. It also sandboxes access to registry keys." 设计 §10"应用级隔离与虚拟化，不是完整虚拟机或绝对系统级安全边界"诚实。✅
- 设计没有臆造配置参数：§5.1 明确"具体配置键与命令行必须由所选版本官方文档和实验确定，适配器不得臆造参数"。✅

**新发现（扣分点，见下）**：官方 FAQ 原文 "Sandboxie **does not typically prevent the exfiltration of user data** by processes running under its supervision without advanced configuration, as the default file and registry access scheme is **Allow Read to anything except when the user specified a particular path to be closed**. However, by careful configuration of the **ClosedFilePath and ClosedKeyPath** settings, you can achieve this goal as well." 即**默认 allow-read，必须显式配置 ClosedFilePath 才能拒绝读个人目录**。设计 §5.2.3 要求"默认拒绝沙箱读取日常 Chrome/Edge User Data"并做 Canary 真实验收，方向正确；但全文**没有点出 ClosedFilePath/ClosedKeyPath 这个必须配置的机制**，实施者若按"Sandboxie 默认隔离"直觉实现，Canary 验收会失败却不知根因。建议在设计 §5.2 补一句显式配置要求。这是**实施可操作性的缺口，不推翻路线选择**。

### 2. 一点击可用（任务第 2 项）

- §1.2 日常唯一动作 = 点击 + 必要 UAC；§2 流程图 A→Q 全链自动，无手动选节点/配置浏览器/选档案/确认恢复项。**除 UAC 外无手动步骤** ✅
- 一次性部署（装 Sandboxie 驱动/签名/浏览器）明确从日常动作剥离（§1.1），部署未完成时"一键动作在系统修改前失败关闭，显示阻塞原因，不退回到无沙箱模式后显示隔离成功" ✅ — 这是防"假成功"的关键，写到了。
- 校验与回滚闭环完整：§2 R→S→T/U 分支覆盖"回滚回读完整/不完整"两种情况，不完整则保留恢复点允许重复恢复 ✅；§9.1 任一项 UNKNOWN 都不成功 ✅。

### 3. GAP-1 / GAP-2 定论站得住（任务第 3 项）

我亲自核了当前源码（HEAD 613035a）与设计的引用，全部对齐：

- GAP-1：设计的目标顺序 `set_dns → enable_kill_switch → flush_dns_cache → live_geo → set_region(real)` 正确；旧实现确为 `set_region(node) → enable_kill_switch`（apply.py:729-730），且 `flush_dns_cache` 在成功链 Kill Switch 后的非 dry-run 分支（:737-738），GeoIP 异常是 `except Exception: pass`（:741-747）。设计删前置 set_region、GeoIP 失败关闭、清缓存前置到 Kill Switch 后——三点都击中真实缺口 ✅
- GAP-2：失败路径当前为 `dns_core.restore → backend.restore`（:762-769），**无清缓存**；手动 restore 才有（:912-913）。设计把 `flush_dns_cache` 补在网络恢复完成后、状态清理前，并要求"异常不静默吞、finally 语义、失败保留状态" ✅
- 浏览器档案纳入外层事务、失败触发完整回滚 ✅（与我此前给的定论输入一致，且更严格）
- 95/70/30 评分属实（nodes.py:156/158/159）；`health.best(prefer_pure=True)` 参数真实存在（health.py:154），设计 §2.1 第 2 条引用无误 ✅
- 公共接口 `apply/restore/status` 与 Node/ProbeResult/ApplyReport 保持（DESIGN_V01 §3.1）✅

设计定论与我独立复核（`results/2026-12-18-workbuddy-project-docs-verify.review.md`）及我的 `GAP-1-GAP-2-定论输入.md` 逐条一致，且更严格，**站得住**。

### 4. 住宅 IP 表述诚实（任务第 4 项）

- §6.1 明确"隔离层**不能把机房 IP 变成住宅 IP**"，住宅也不天然更安全 ✅
- §6.2 明确 95/70/30 只是连接前名称启发式、不是验证结论；矛盾时以实测标签展示；检测不到显示"住宅属性未知/未确认"，不把未知归类住宅、不靠 95 分补写结论 ✅
- 节点来源写清（用户本地 VPN 软件，UsEnv 不提供/买卖/内置）✅
- 没有夸大。✅

### 5. 能力边界完整（任务第 5 项）

逐项对照任务点名的五项：GPS（§10 桌面 Windows 无 GPS、不改不伪造）✅；指纹（不做浏览器/硬件/Canvas/字体/WebGL/设备指纹伪造）✅；检测保证（不保证任何平台检测不出、不承诺绕过风控）✅；管理员权限（需管理员装驱动、必要时 UAC、无权限失败不绕过）✅；节点来源（本地 VPN 软件）✅。
额外加分：Sandboxie 应用级边界、TUN 期间其它宿主应用共享出口不承诺双出口、回滚不能撤销外部副作用、部署前须核实许可与 build 兼容性——都写到了。

### 6. 证据与合规核验

- LF SHA-256 抽验 **3/3 逐字一致**：设计文档 297 行 `d2aa002b…`、校验脚本 87 行 `40ff4fdd…`、校验输出 46 行 `53fab1cb…` ✅
- 校验脚本 43/43 CHECK PASS、连续两次 rc=0 逐字一致（我复看了输出尾部 `failures=0`）✅
- a0d2515 之后本轮提交仅新增设计/结果/证据/任务文件；**未改任何既有 us-env 产品代码或历史设计文件**（校验脚本也程序化核对过）✅

### 7. 评分（0–40）

| 维度 | 得分 | 依据 |
|---|---:|---|
| 完成度 | 10 / 10 | 五项任务要求全覆盖，另附一键流程、状态锁、实施顺序、验收门槛。 |
| 正确性 | 9 / 10 | GAP-1/2 定论、源码事实、接口引用、住宅 IP 口径全部实证正确；扣 1：§5.2"默认拒绝读个人目录"未点出 ClosedFilePath/ClosedKeyPath 显式配置机制（官方 FAQ 证实默认 allow-read），实施者按默认配置会导致 Canary 验收失败。 |
| 证据质量 | 10 / 10 | 哈希 3/3 一致、43/43 CHECK、双跑逐字一致、源码事实程序化核对、官方 FAQ 可追溯。 |
| 合规性 | 9 / 10 | 未改产品代码/历史设计/agent-hub、未装软件、未做真实系统变更；扣 1：Sandboxie-Plus 的许可与具体版本部署前才核实（设计已诚实标注为待办，非本轮缺陷，但实施门禁需 Muse 明确）。 |

**VERDICT: PASS 38/40。** 设计可作为实施输入。

### 8. 返工项（建议 Muse 派下一轮，交豆包补设计，不阻塞实施启动）

1. **R1（必补，小）**：设计 §5.2 补一句 —— Sandboxie 默认 allow-read，必须在适配器配置中显式设置 `ClosedFilePath` / `ClosedKeyPath` 关闭日常 Chrome/Edge User Data 与个人目录，Canary 验收才能通过；引用官方 FAQ 原句。依据：官方 FAQ 明确默认 allow-read、需 ClosedFilePath 才能拒绝读。
2. **R2（门禁，交 Muse 定）**：实施任务开始前，Muse 需明确 Sandboxie-Plus 的许可/版本选择（设计已列为部署前核实项），避免实施中途才发现许可阻塞。

### 9. 观察项（不计扣）

- 设计 §11 把"WorkBuddy 独立评审"列为实施第 1 步，本评审已完成（PASS），可进入第 2 步 spike。
- 本评审未验证 Windows 家庭版真机 build、Sandboxie 驱动实际行为、来宾网络——按任务边界属后续真机专项（§9.2），不在此轮扣分。
