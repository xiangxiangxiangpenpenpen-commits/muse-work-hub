# us-env v0.4 Windows 11 家庭版一键隔离真机矩阵验收清单

> 本清单对应 `DESIGN_V04_HOME_ISOLATION.md` §9.2 与 §11 第 4 步真机部分。它只是一份人工验收操作单，不是验收结果，也不表示 Sandboxie、浏览器隔离、真实节点或出口 DNS 已经通过。
>
> **所有项目均由老大在自有、可恢复快照的 Windows 11 家庭版受控测试机中人工执行。** 豆包、WorkBuddy、CI 和预检脚本不得借本清单自动安装 Sandboxie、连接真实节点、执行真实 apply/restore、修改注册表/防火墙/DNS，或代替老大勾选 PASS。

## 0. 执行边界、记录规则与当前源码门禁

### 0.1 共同前置条件

1. 使用 64 位 Windows 11 家庭版测试机或可恢复虚拟机；先建立已验证可回滚的系统快照，记录仓库 commit、Windows 版本/build/补丁、Python 版本和测试账号。
2. 只使用合成文档、注册表值、浏览器测试档案和专用测试节点。不得使用生产账号、真实 cookies、真实订阅截图或含个人数据的文件做 Canary。
3. 真实操作使用管理员 PowerShell；只读预检可先普通权限运行，权限不足必须原样记录。除必要 UAC 外，不为“凑通过”关闭签名验证、TLS 验证、防火墙或 Sandboxie 闭路径。
4. 除特别注明外，命令工作目录为仓库的 `us-env` 目录。`<STAMP>`、`<BOX>`、`<TID>`、`<START>`、`<SBIEINI>` 等占位符必须替换为当次真实值；不得原样照抄后把报错当产品缺陷。
5. 初始结果全部为 `UNKNOWN`。`PASS` 必须有当次真实原始证据；`dry-run`、Linux、mock、合成 inspector、命令计划、静态配置或旧记录均不能替代。
6. 任一项失败，先保存现场和恢复输出，再决定是否进入下一项。不得手删状态文件、手删他人沙箱、重启掩盖现场或修改原始证据来制造 PASS。

### 0.2 证据目录、命名和哈希

- 统一目录：`results/evidence/real-machine/`。每次验收使用 UTC 时间戳 `STAMP=YYYYMMDDTHHMMSSZ`。
- 建议命名：`home-<STAMP>-<编号>-<项目>.<扩展名>`；原始输出加 `-output.txt`，截图加 `-screen.png`，抓包加 `-capture.pcapng`。预检工具默认生成的 `precheck-<UTC>.md` 可直接使用，并在主记录中建立对应关系。
- 每项均记录：执行人、开始/结束时间（含时区）、机器与仓库 commit、工作目录、是否管理员、完整命令/操作、退出码、未删节 stdout/stderr、实际结果和恢复动作。
- 文本证据使用 **SHA-256、LF 归一化**，并保存同名 sidecar；CRLF/CR 先统一为 LF，其它字节不变。修改正文后必须重算：

  ```powershell
  python -c "from pathlib import Path; import hashlib; p=Path(r'待填文本路径'); b=p.read_bytes().replace(b'\r\n',b'\n').replace(b'\r',b'\n'); print(hashlib.sha256(b).hexdigest(), p)"
  ```

- PNG、PCAPNG、安装包等二进制文件不得做 LF 转换；用 `Get-FileHash -Algorithm SHA256`，sidecar 注明 `RAW-BINARY`。原始公网 IP 等隐私证据可只保存在受控本机，入库使用脱敏副本并保留原文件哈希，不得把真实节点 raw/secret/订阅写入仓库。
- 每条命令保存真实退出码。Sandboxie `Start.exe` 返回 0 不等于异步内容删除完成；仅看到进程或配置也不等于隔离边界生效。

### 0.3 当前实现必须先知道的阻断点

以下是对本清单编写时源码的只读核对，不是伪造的真机结果；若验收 commit 已变化，先重新核对源码：

1. `gui.py` 的 `home_engage()` 调用 `home_isolation.engage(node)` 时未传 `deployment_record`，而 `sandboxie_backend.preflight()` 对缺失记录会返回 `LICENSE_UNKNOWN`。因此当前真实 GUI 一键链路可能在 Sandboxie 预检处以 `SANDBOX_PREFLIGHT_FAILED` 失败关闭。**直接命令行传入人工部署记录只能证明后端预检，不能证明 GUI 已接线。**
2. **代码补证与外层接线已实现、待真机复核**：`sandboxie_backend.process_identity_report()` 支持 PID + 映像路径 + StartTime 三要素核验，`SandboxieLifecycle.launch()` 已在启动前排除沙箱既有 PID，并对新增 PID 的首次身份与第二次观测执行严格比对；身份接口或输出缺失均按 UNKNOWN 失败关闭，不再回退旧四参数 PID-only 判定。真机仍须复核同名宿主进程/PID 复用及真实 CIM 时间/路径采集，未实测前不得把“同名宿主进程不混淆”判为完整 PASS。
3. **代码补证与来宾出口校验已实现、待真机复核**：`home_isolation.engage()` 已在浏览器身份回读后、`phase=isolated` 前接入本事务 `Start.exe /box:` 来宾探针；active 阶段核验出口 IP 来源、DNS 代理路径、DoH 直连阻断及 TCP/UDP 53 阻断，proxy-stopped 阶段核验代理停止、无直连/DNS 回落和代理恢复回读，随后再次执行 active 探针确认恢复。严格 JSON 任一缺失、失败或 UNKNOWN 均进入既有回滚链，宿主 `core_apply` 结果不得冒充来宾证据。真实探针输出、代理核心唯一归属、停止/恢复时序及实际网络路径仍须老大在受控真机复核，未实测前不得判隔离验收通过。
4. `SandboxieLifecycle.cleanup()` 在真实 `delete_sandbox` 返回成功后仍固定加入 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`。因此当前真实一键恢复应保留 UNKNOWN 和恢复点；这不是可忽略的普通提示，完整恢复不得判 PASS。
5. **代码补证与清理双回读已实现、待真机复核**：`SandboxieLifecycle.cleanup()` 已在 `delete_sandbox` 后通过 `queryex FileRootPath` 取得本事务内容根，独立检查原根及 `__Delete_<box>_*` 待删除目录，并对 `spec.box_name` 配置节执行移除前枚举、整节移除和移除后枚举。只有删除发起、内容根为空和配置节移除均确认时才解除 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`；命令失败、输出不可解析或有残留均保持 UNKNOWN。默认根无法展开、真实异步删除时序、事务档案和状态恢复点仍须真机验收，不得手工清理后倒填“自动恢复成功”。

## 1. Sandboxie 安装、签名、版本及服务核对

- **执行人**：老大，在受控环境人工执行。
- **目的**：证明安装来源、稳定版本、签名、驱动、服务和桌面浏览器满足家庭版部署前提，并留下升级/卸载/服务恢复证据。
- **前置条件**：系统快照可回滚；已记录 Windows build；只访问 Sandboxie 官方渠道；未下载第三方“破解版”或未知驱动。
- **受控操作步骤**：
  1. 安装前先执行第 2 项的三条只读预检并保存“before”记录。
  2. 人工打开官方下载页 `https://sandboxie-plus.com/downloads/`，选择当次稳定版而非来源不明构建；记录页面 URL、发布版本、发布时间、目标架构、许可说明核对时间和安装包 URL。
  3. 安装前对安装包执行 `Get-FileHash -Algorithm SHA256`、`Get-AuthenticodeSignature -LiteralPath <安装包> | Format-List`；记录签名状态、签名主体和时间戳。签名主体须与官方发布信息相互印证，不凭空硬编码发布者名称。
  4. 核对无误后人工安装并只接受必要 UAC。安装后运行 `python tools/real_machine_check.py`，保存 `Start.exe`、`SbieIni.exe`、版本、签名、驱动、服务和 Chrome/Edge 探测 JSON。
  5. 另用 `Get-AuthenticodeSignature` 核对 `Start.exe` 与 `SbieDrv.sys`，用 `Get-CimInstance Win32_Service -Filter "Name='SbieSvc'"` 记录服务状态；版本以实际文件 `VersionInfo.ProductVersion` 与界面“关于”交叉核对。
  6. 在另一份可恢复快照副本中分别做稳定版升级、卸载和服务异常后的受控恢复测试；每项单独记录。未完成就保持 UNKNOWN，不能拿安装成功替代。
- **预期结果**：来源可追溯；安装包、`Start.exe` 和驱动签名均为 `Valid`；安装后版本明确；`Start.exe`/`SbieIni.exe` 路径存在；服务为 Running；至少一个受支持的桌面 Chrome/Edge 路径、版本和签名可确认。升级、卸载和服务恢复都有独立真实结果。
- **证据记录方式**：`home-<STAMP>-01-install.md`、`-installer-signature-output.txt`、`-postinstall-precheck.md`、`-screen.png`；升级/卸载另用 `01b-upgrade`、`01c-uninstall`、`01d-service-recovery` 前缀。
- **失败判定**：来源/许可/版本/build 任一项 UNKNOWN，任一必需签名非 Valid，驱动或服务异常，只有 Modern/UWP 浏览器，或把许可推测当确认，均不得进入真实一键链路。安装失败原样记 FAIL，不降级成无沙箱模式。

## 2. 安装前后只读预检与家庭版闸门对照

- **执行人**：老大，在受控环境人工执行。
- **目的**：区分旧 Windows Sandbox 的 Pro/Enterprise 闸门与新 Sandboxie 家庭版能力预检，证明安装前后字段变化真实可读。
- **前置条件**：第 1 项安装前基线和安装后文件证据齐全；未设置 `USENV_DRY_RUN`；部署许可尚未核实时不得填 `license_verified=true`。
- **受控操作步骤**：
  1. 安装前、安装后均在 `us-env` 目录保存以下命令完整输出与退出码：

     ```powershell
     python -m us_env.main --sandbox-preflight
     python -c "import json; from us_env.sandboxie_backend import preflight; print(json.dumps(preflight(), ensure_ascii=False, indent=2))"
     python tools/real_machine_check.py
     ```

  2. 对照前后 `os_edition`、`windows_build`、`start_exe`、`sbieini_exe`、`sandboxie_version`、签名、驱动、服务、浏览器和 `errors`。安装前缺失应保留真实错误，不得手填版本。
  3. 许可核实后，建立不含凭据的部署记录 JSON，字段严格为 `schema_version=1`、实际 `windows_build`、实际 `sandboxie_version`、经官方文本核实的 `license_tier`、`license_verified=true`、官方 HTTPS `evidence_url`。再用实际路径执行以下直接后端预检并保存报告；它不会把记录接入 GUI：

     ```powershell
     python -c "import json; from pathlib import Path; from us_env.sandboxie_backend import preflight; p=Path(r'<部署记录JSON绝对路径>'); record=json.loads(p.read_text(encoding='utf-8')); print(json.dumps(preflight(deployment_record=record), ensure_ascii=False, indent=2))"
     ```

  4. 核对旧报告与家庭版报告是两套不同后端，不得将旧 Pro 闸门报错“修复”为假 PASS。
- **预期结果**：旧 `--sandbox-preflight` 在家庭版上继续按旧设计返回 `UNSUPPORTED_EDITION`，这不代表 Sandboxie 不支持家庭版。新后端只要求 Windows 11 64 位，安装后不再出现 `START_EXE_MISSING`、`SBIEINI_EXE_MISSING`、`SANDBOXIE_VERSION_UNKNOWN` 等安装缺失错误；只有部署记录与 build/版本/许可全部匹配时，直接后端报告才可能 `ok=true`。
- **证据记录方式**：`home-<STAMP>-02-preflight-before-output.txt`、`-02-preflight-after-output.txt`、`-02-deployment-record.json`、`-02-comparison.md` 及各自 `.sha256`。
- **失败判定**：把旧闸门的 `UNSUPPORTED_EDITION` 直接当成家庭版后端结论，或把新后端“不再要求 Pro”写成 `ok=true`，均为口径错误。缺 `deployment_record` 时 `LICENSE_UNKNOWN` 必须保留；GUI 未传入记录的问题按第 3 项单独判阻断。

## 3. GUI 一键隔离全链与状态摘要

- **执行人**：老大，在受控环境人工执行。
- **目的**：验证一次点击实际完成核心九步和本事务 Sandboxie 配置/启动，状态真实进入 `phase=isolated`，失败时整体回滚。
- **前置条件**：第 1、2 项通过；专用测试节点可用且原为 UNKNOWN 的住宅属性不被臆测；无活动或旧恢复状态；真实模式下未设置 `USENV_DRY_RUN`；GUI 启动前再次确认快照。
- **受控操作步骤**：
  1. 管理员终端运行 `python -m us_env.gui`，保存启动日志和“真机验收前未交付”首屏截图。
  2. 点击“v0.4 家庭版一键隔离”中的“一键隔离”，只经过必要 UAC，不手选沙箱、目录、DNS、时区或浏览器档案。
  3. 保存完整报告和 GUI 日志，并用以下只读命令保存 `home_isolation.status()` JSON；记录 `phase/ok/dry_run/delivered/active/steps/errors/unknowns/recovery_point`：

     ```powershell
     python -c "import json; from us_env.home_isolation import status; print(json.dumps(status(), ensure_ascii=False, indent=2))"
     ```

  4. 只读查看 `%LOCALAPPDATA%/UsEnv/apply-state.json` 的 `home_isolation`，记录 `transaction_id`、`box_name`、`stage`、`sandbox_configured`、`browser_launched`、`browser_pids` 和 `isolation_active`，不要复制任何节点配置。
  5. 从可用原始报告/日志核对核心顺序：`snapshot → switch_node → set_tun → set_dns → enable_kill_switch → flush_dns_cache → live_geo → set_region → verify`；再核对 `sandbox_configure → sandbox_config_readback → browser_launch → browser_pid_readback`。若 GUI 未暴露核心九步原始证据，该子项保持 UNKNOWN。
- **预期结果**：发布目标为真实模式 `phase=isolated`、`ok=true`、`active=true`、`dry_run=false`、`delivered=false`，沙箱配置和浏览器启动字段为 true，核心与 Sandboxie 步骤顺序有原始证据。`delivered=false` 在全矩阵与独立评审完成前是正确状态。
- **证据记录方式**：`home-<STAMP>-03-engage.md`、`-03-engage-output.txt`、`-03-status.json`、`-03-gui-screen.png`；脱敏状态副本命名为 `-03-state-redacted.json`。
- **失败判定**：当前若出现 `LICENSE_UNKNOWN → SANDBOX_PREFLIGHT_FAILED`，应记为已知 GUI 许可接线阻断，并核对核心是否回滚；不得通过直接函数调用绕过 GUI 后判本项 PASS。任何 dry-run、缺少九步证据、非美国真实出口、UNKNOWN、未启动本事务浏览器或失败后残留未恢复均不通过。

## 4. 浏览器进程归属及 Chrome / Edge 分组

- **执行人**：老大，在受控环境人工执行。
- **目的**：证明浏览器确实在本事务沙箱内，PID、映像路径和启动时间不混淆同名宿主进程；Chrome 与 Edge 分别有证据。
- **前置条件**：第 3 项目标链路已进入隔离态；取得当次 `<BOX>`、`<START>` 和状态中的浏览器 PID；另有同名宿主浏览器作对照。
- **受控操作步骤**：
  1. 执行 `<START> /box:<BOX> /listpids`，保存原始输出；逐 PID 用 `Get-CimInstance Win32_Process` 记录 `ProcessId`、`ExecutablePath`、`CreationDate`。
  2. 启动一个使用空测试档案的宿主 Chrome/Edge 对照进程，重复映像路径和启动时间记录；不得用窗口标题或进程名代替事务身份。
  3. 对照状态 `browser_pids`、`/listpids`、映像路径和 `CreationDate`，确认集合一致且没有宿主 PID。
  4. Chrome 与 Edge 分别验收。自动选择逻辑优先 Chrome；Edge 分支应在 Edge-only 的受控快照/测试机中复跑，不为测试卸载日常浏览器。没有 Edge-only 条件时 Edge 子项为 UNKNOWN。
  5. 保存一次异常退出后的 PID 回读，供第 12 项恢复测试使用。
- **预期结果**：所有受管浏览器 PID 均属于 `<BOX>`，映像路径与预检选择一致，StartTime/CreationDate 与当次启动一致；同名宿主进程未被认领或终止。Chrome、Edge 各有独立结果。
- **证据记录方式**：`home-<STAMP>-04-chrome-process.txt`、`-04-edge-process.txt`、`-04-host-control.txt`、`-04-process-screen.png`。
- **失败判定**：只有 `/listpids` 而无映像路径/StartTime，不得判完整 PASS；当前自动身份函数的 PID-only 缺口须单列。任何宿主 PID 混入、浏览器实际在宿主运行、Edge 无实测却写 PASS 均为失败。

## 5. 沙箱内文件写入与宿主个人目录不可写

- **执行人**：老大，在受控环境人工执行。
- **目的**：分别证明“写入被虚拟化到本事务沙箱”和“宿主个人目录不可写”，不把两种结论混为一谈。
- **前置条件**：已定位当次沙箱内容查看方式；只使用合成文本；记录宿主测试路径初始不存在或 Canary 原始哈希。
- **受控操作步骤**：
  1. 在沙箱内浏览器生成并下载/另存一个不含敏感信息的文本到受控测试路径，记录浏览器保存对话框和实际路径；宿主同路径必须另做 `Test-Path` 与目录枚举。
  2. 通过 Sandboxie Plus 的沙箱内容查看界面定位该文件，保存文件内容、大小、时间和沙箱归属截图。默认内容根不确定时保持 UNKNOWN，不猜 `C:\Sandbox`。
  3. 补充用 `<START> /box:<BOX> powershell.exe ...` 在非闭路径写入第二个合成文件，验证宿主同路径不存在、沙箱内容视图存在；该补充不能替代浏览器下载子项。
  4. 尝试在沙箱内向 Desktop/Documents/Downloads 的合成 Canary 所在目录写入，保存访问拒绝和宿主 Canary 前后哈希。
- **预期结果**：浏览器及补充进程的新增写入只出现在本事务虚拟化层，宿主目标路径无同名新增文件；闭路径写入被拒绝，宿主 Canary 字节不变。
- **证据记录方式**：`home-<STAMP>-05-browser-write.md`、`-05-write-screen.png`、`-05-host-readback-output.txt`、`-05-canary-hashes.txt`。
- **失败判定**：宿主路径出现新增内容、宿主 Canary 改变、只看到“隐私模式”而无虚拟化文件证据，或浏览器子项失败后只用 PowerShell 结果替代，均不通过。

## 6. 日常浏览器数据与个人文件拒绝读取

- **执行人**：老大，在受控环境人工执行。
- **目的**：验证 `ClosedFilePath` 真正拒绝读取日常 Chrome/Edge User Data 和个人目录，而不是仅配置字段存在。
- **前置条件**：宿主日常浏览器已关闭；仅在对应 User Data 和 Documents/Desktop/Downloads 创建唯一合成 Canary 文本，不复制真实 cookies/历史/登录态。
- **受控操作步骤**：
  1. 在宿主创建 `USENV_CANARY_<STAMP>` 文本，记录路径和 LF SHA-256； Canary 不含账号或真实个人数据。
  2. 用 `SbieIni.exe query <BOX> ClosedFilePath` 保存回读，确认 Chrome/Edge User Data 与个人目录均在实际配置中。
  3. 在沙箱内浏览器用 `file:///` 地址访问各 Canary，保存完整错误页面；再用沙箱内 PowerShell `Get-Content -LiteralPath <Canary>` 作独立拒绝读取探针，保存退出码/异常类别。
  4. 检查全新事务档案无宿主历史、扩展、同步和日常 cookies；截图只能展示合成页面，不能拍摄真实账号数据。
  5. 验收全部结束后，在确认恢复完成的条件下删除宿主合成 Canary，并另记清理结果；不得提前删除影响复核。
- **预期结果**：每个闭路径的浏览器和独立探针均无法读取 Canary；宿主原文件仍可读且哈希不变；事务档案未带入日常浏览数据。
- **证据记录方式**：`home-<STAMP>-06-closed-file-readback.txt`、`-06-browser-denied-screen.png`、`-06-probe-output.txt`、`-06-profile-screen.png`。
- **失败判定**：任一 Canary 内容在沙箱内可见，闭路径回读缺失，或只凭“没有自动登录”推断文件不可读，均为实施缺陷；不得归因成 Sandboxie 天然能力不足。

## 7. 注册表虚拟化与 ClosedKeyPath 拒绝读取

- **执行人**：老大，在受控环境人工执行。
- **目的**：分别验证非闭键写入虚拟化、宿主不可见，以及 Chrome/Edge 闭键的读取拒绝。
- **前置条件**：已取得 `<BOX>`、`<START>`、`<SBIEINI>`；仅使用 `UsEnvHomeMatrix-<STAMP>` 合成键/值；宿主 Canary 有独立备份和清理记录。
- **受控操作步骤**：
  1. 执行 `<SBIEINI> query <BOX> ClosedKeyPath`，确认 `HKCU\Software\Google\Chrome` 与 `HKCU\Software\Microsoft\Edge` 回读完整。
  2. 宿主在实际闭键下创建唯一合成 Canary 值并确认宿主可读；通过 `<START> /box:<BOX> reg.exe QUERY ...` 在沙箱内读取同值，保存访问拒绝与退出码。
  3. 在非闭测试键 `HKCU\Software\UsEnvHomeMatrix-<STAMP>` 内，由沙箱内 `reg.exe ADD` 写入合成值；沙箱内 QUERY 应成功，宿主 QUERY 同键应不存在或不含该值。
  4. 恢复后再次回读宿主和沙箱；只在证据保存完成后清理宿主人工创建的 Canary 键，不手删 Sandboxie 虚拟化内容冒充自动清理。
- **预期结果**：闭键 Canary 在宿主可读、沙箱内拒绝读取；非闭键写入在沙箱内可见而宿主不可见；恢复后无本事务虚拟值残留。
- **证据记录方式**：`home-<STAMP>-07-closed-key-readback.txt`、`-07-registry-canary-output.txt`、`-07-virtualization-output.txt`。
- **失败判定**：沙箱可读取闭键 Canary、宿主出现虚拟写入、只有配置截图而无正反向读取证据，或用宿主手动删键冒充虚拟化，均不通过。

## 8. 宿主与来宾网络、DNS、防直连及出口时区

- **执行人**：老大，在受控环境人工执行。
- **目的**：独立证明宿主和沙箱内来宾的真实出口、DNS、DoH、53 阻断、代理失效不直连与时区一致，复用 `REAL_MACHINE_CHECKLIST.md` 的 V02 验证思路但不复用旧结果。
- **前置条件**：核心九步和沙箱进程身份已有真实证据；准备受控抓包；物理出口基线已保存在本地；未把节点名称当住宅证明。
- **受控操作步骤**：
  1. 宿主保存 `python -m us_env.main --status`、`Get-TimeZone`、`Get-Culture`、`Get-WinHomeLocation`、真实 HTTPS GeoIP 原始返回和 `https://edns.ip-api.com/json/` 返回。
  2. 在沙箱内浏览器分别访问 HTTPS `ipinfo.io/json`、`ipapi.co/json/` 与 EDNS 探针，保存当次原始响应；来宾出口 IP 应与当次事务宿主隔离出口一致、国家为 US，GeoIP 时区与系统实际时区一致。
  3. 通过 `<START> /box:<BOX> ...` 在来宾上下文执行只读网络探针，分别验证 DoH 443 有效应答、独立 DNS resolver 归属、IPv4/IPv6 × TCP/UDP 53。具体命令复用 V02 清单第 5–7 项并逐条保存，不因宿主防火墙规则存在就跳过实测。
  4. 使用来宾浏览器开发者工具只读查看 `Intl.DateTimeFormat().resolvedOptions().timeZone`（无法取得则 UNKNOWN），与 GeoIP 和 Windows 时区三方对照；不修改 GPS 或伪造定位。
  5. 在专用测试快照中人工停止代理核心，观察来宾浏览器及独立探针：不得获得真实物理出口直连。保存失败类型、抓包和 Kill Switch 状态；测试后先恢复代理，再决定继续或一键恢复。
  6. 恢复后重复宿主出口、DNS、时区和物理路径回读，确认回到基线。
- **预期结果**：宿主与来宾各自都有真实出口、DoH、resolver、四组 53 证据；两者均 US 且属于同一事务出口；时区一致；代理停止时无物理直连；恢复后回到原网络路径。住宅属性仍按节点实测，未知就写未知。
- **证据记录方式**：`home-<STAMP>-08-host-network.json`、`-08-guest-network.json`、`-08-doh-output.txt`、`-08-dns53-capture.pcapng`、`-08-proxy-stop-output.txt`、`-08-timezone-screen.png`。
- **失败判定**：用宿主结果推断来宾、只凭公共 DNS 地址判断归属、任一请求失败却填 false/成功、代理停止后直连、GeoIP/系统/浏览器时区不一致均无通过。当前实现无独立来宾校验时，该缺口必须标记，不能因 `phase=isolated` 判 PASS。

## 9. 一键恢复、异步删除回读、宿主残留与恢复点

- **执行人**：老大，在受控环境人工执行。
- **目的**：验证只清理本事务沙箱/档案并完整恢复核心；异步删除必须独立回读，UNKNOWN 时恢复点不得丢失。
- **前置条件**：已保存隔离前 DNS/DoH/防火墙/TUN/节点/时区/地区基线和本事务 `<BOX>/<TID>`；没有他人 DefaultBox 或并行事务被纳入清理。
- **受控操作步骤**：
  1. 点击 GUI“家庭版一键恢复”，保存完整报告和日志；记录 `sandbox_terminate`、`sandbox_terminate_readback`、`sandbox_delete_contents`、核心 restore、最终 DNS 缓存清理等实际步骤。
  2. 用 `<START> /box:<BOX> /listpids` 回读进程；通过 Sandboxie 内容视图和实际内容根独立回读本事务文件是否消失，记录删除发起时间、每次回读时间和结果。`delete_sandbox` 的 rc=0 单独不算完成。
  3. 用 `<SBIEINI> query *` 检查本事务配置节是否残留；检查事务 BrowserUserData、宿主新增文件/注册表值、他人沙箱与他人浏览器是否保持原状。
  4. 回读 DNS、DoH、四条 53 阻断规则、TUN、节点选择、Kill Switch、时区、文化和 home location，与基线逐项比较；确认末步 DNS 缓存清理真实执行。
  5. 检查 `%LOCALAPPDATA%/UsEnv/apply-state.json`、`dns-state.json` 及家庭版恢复点。只有全部恢复和回读成功才允许自动清理；出现 UNKNOWN 时必须保留并重复“一键恢复”，不得手删。
- **预期结果**：发布目标为进程空、内容根空、本事务配置与档案无残留、核心全部回基线、恢复点清理、GUI 回到未交付且无“需恢复/确认”。他人对象不变。
- **证据记录方式**：`home-<STAMP>-09-disengage-output.txt`、`-09-delete-readback.txt`、`-09-box-inventory.txt`、`-09-host-residue.md`、`-09-core-restore-output.txt`。
- **失败判定**：当前若返回 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`，本项保持 UNKNOWN/FAIL 且恢复点必须存在；不得写成“已完全恢复”。配置节/档案残留、核心任一项未回基线、误删他人对象、手删恢复点或只凭删除命令 rc=0 均不通过。

## 10. 状态、日志、GUI 与证据脱敏抽查

- **执行人**：老大，在受控环境人工执行。
- **目的**：证明节点 raw、密码、Clash secret、订阅 URL、restart command 和测试登录态不进入状态、错误、日志、GUI 报告或仓库证据。
- **前置条件**：使用专用测试配置和唯一合成 Canary；真实秘密只在受控本机比对，不复制进结果文件；准备脱敏副本生成记录。
- **受控操作步骤**：
  1. 在测试节点/订阅中使用唯一的非生产 Canary 标记；无法安全注入时，只在本地对真实值做等值扫描，证据仅记录命中计数，不记录秘密正文。
  2. 在成功、预检失败、沙箱失败、核心恢复异常和恢复 UNKNOWN 各类可取得现场中，检查 `%LOCALAPPDATA%/UsEnv` 状态、GUI 报告/日志、诊断 JSON 和本项证据。
  3. 用固定字符串扫描 Canary，并递归检查 `raw/secret/password/uuid/restart_command` 等禁用字段；区分允许的事务 `transaction_id` 与节点 UUID，不能误删事务所有权证据。
  4. 对入库截图和 JSON 做人工复查；脱敏副本保留原文件本地哈希和处理说明，命中秘密时先隔离证据，不提交仓库。
- **预期结果**：所有状态、errors、unknowns、日志、GUI 和入库证据均无 raw/secret/订阅/登录态；异常只保留稳定错误码和必要事务标识；扫描命令、文件清单和命中计数可复核。
- **证据记录方式**：`home-<STAMP>-10-redaction-scan.txt`、`-10-file-list.txt`、`-10-gui-redacted-screen.png`、`-10-state-redacted.json`。
- **失败判定**：任一真实或合成秘密进入证据，扫描输出本身泄露秘密，或以“没看到”代替可重放扫描均不通过。发生泄露时停止提交并按凭据泄露流程处理。

## 11. GUI“真机验收前未交付”标注全程核验

- **执行人**：老大，在受控环境人工执行。
- **目的**：确保编排成功、失败和恢复 UNKNOWN 都不会提前摘牌或误导为正式可用。
- **前置条件**：保存第 3、9 项各阶段现场；本清单尚无全项 PASS 与独立评审结论。
- **受控操作步骤**：
  1. 首屏核对 LabelFrame 文案 `v0.4 家庭版一键隔离（真机验收前未交付）` 和阶段初始值 `未交付`。
  2. 在一键隔离成功报告中核对标题 `编排阶段完成（真机矩阵未验收，仍未交付）`，JSON `delivered=false`。
  3. 在预检失败、沙箱失败和恢复 UNKNOWN 报告中核对明确错误/需恢复提示；不得显示“已完全恢复”或“正式可用”。
  4. 恢复后再次截图首屏和阶段标签；即使目标恢复成功，也仍应保持未交付，直到全部真机项和独立评审通过。
- **预期结果**：四个阶段的文案、`delivered=false` 和 UNKNOWN 提示一致；没有仅靠修改文案代替功能验收的情况。
- **证据记录方式**：`home-<STAMP>-11-label-initial.png`、`-11-label-isolated.png`、`-11-label-failed.png`、`-11-label-restored.png`、`-11-label-check.md`。
- **失败判定**：任一阶段提前摘牌、`delivered=true`、UNKNOWN 被写成完全恢复，或测试人员手工改文案后判通过，均不通过。

## 12. 异常退出、重启、真实故障注入及 dry-run 状态隔离

- **执行人**：老大，在受控环境人工执行。
- **目的**：完成 DESIGN_V04 §9.2 的真实异常与回滚矩阵，证明任一失败不会跳过其余安全撤销，且 dry-run 不碰真实状态目录。
- **前置条件**：每个子项从独立可恢复快照开始；已有基线和恢复点；没有安全可控的真实故障方法时对应子项保持 UNKNOWN，不用离线 65 项矩阵替代。
- **受控操作步骤**：
  1. **异常退出/重启**：隔离态分别关闭来宾浏览器异常退出、重启 Windows；重启后先只读记录状态、沙箱 PID、核心配置，再执行家庭版恢复，保存跨进程恢复证据。
  2. **核心故障点**：在切节点、TUN、DNS、Kill Switch、清缓存、GeoIP、地区、沙箱、事务档案、最终校验各点，由老大选择可恢复的真实失败手段逐项执行；记录实际失败点，不得使用 dry-run 故障注入冒充。
  3. **回滚中再失败**：在受控快照中使一个撤销动作失败，确认其余撤销仍执行、DNS 缓存仍尝试清理、UNKNOWN/恢复点保留且可重复恢复。
  4. **顺序与缓存**：逐项核对核心先撤、v0.1 后恢复、末步 `flush_dns_cache`；GeoIP 失败不得回退节点名时区，任何一步失败不得启动业务页面。
  5. **dry-run 隔离**：在 Windows 设置 `USENV_DRY_RUN=1` 做单独演练，前后对真实 `%LOCALAPPDATA%/UsEnv`、Sandboxie 配置和宿主 Canary 做清单/哈希对照；真实状态目录写入为零才可判该子项 PASS。结束后清除环境变量再开始真实项。
- **预期结果**：所有可执行真实故障子项均失败关闭并完整回滚；恢复失败不跳过其它安全动作；UNKNOWN 保留恢复点；跨重启可恢复；dry-run 与真实状态完全隔离。每个子项有独立 PASS/FAIL/UNKNOWN，不能只给一个笼统总分。
- **证据记录方式**：`home-<STAMP>-12-abnormal-exit.md`、`-12-reboot-restore.md`、`-12-fault-matrix.md`、`-12-rollback-failure.md`、`-12-dryrun-state-diff.txt`；每次原始输出用对应 `-output.txt`。
- **失败判定**：用 mock/dry-run 填真实子项、失败点不明、恢复顺序错误、跳过缓存清理、状态丢失、真实 dry-run 写状态目录，或缺少任一必需故障子项却宣称全矩阵完成，均不通过。

## 13. 汇总签署与摘牌门禁

1. 在 `home-<STAMP>-summary.md` 建立逐项表：项目、实际 commit、结果（PASS/FAIL/UNKNOWN/BLOCKED）、原始证据路径、LF/RAW SHA-256、恢复结果、遗留问题。
2. Chrome/Edge、宿主/来宾、安装/升级/卸载、正常/异常/重启、每个真实故障点必须分行，不得用一个“网络通过”覆盖 UNKNOWN 子项。
3. 所有必需项有真实 PASS 后，交 WorkBuddy 独立复核原始证据、退出码和哈希。豆包自评或清单完成不等于第三方验收。
4. **只有全项真实证据和独立验收均通过，才允许另行修改 GUI 摘牌。** 本任务和本清单本身不修改 GUI，不开放一键入口，不宣称整个应用已可使用。
5. 最终保留能力边界：Sandboxie 是应用级隔离，不是虚拟机或绝对安全边界；不承诺住宅 IP、指纹不可关联、GPS 修改、平台不可检测或并行双出口。
