# 任务结果：家庭版隔离 Sandboxie 适配器 spike

来源任务：`tasks/2026-12-20-doubao-home-isolation-adapter-spike.md`
执行：doubao（依据授权书自主规划）
时间：2026-12-20 02:05 +08:00
认领提交：`71d9696`

## 1. 新增实现

新增 `us-env/us_env/sandboxie_backend.py`（562 行），只实现只读预检、数据校验和命令计划，没有真实写入或生命周期执行器。

### 只读预检

- 固定 PowerShell JSON 查询读取 Windows build/架构、Start.exe、SbieIni.exe、Sandboxie 版本、程序与驱动签名、SbieSvc 状态及 Chrome/Edge 版本和签名；没有调用方拼接命令。
- 接受 Windows 11 64 位家庭版，不检查或要求 Pro/Enterprise、Windows Sandbox、Hyper-V 或 `.wsb`。
- 许可只能由额外人工部署记录确认，且记录中的 build 和 Sandboxie 版本必须与实测一致；证据 URL 限定 Sandboxie 官方站点或官方 GitHub 项目。
- 缺文件、版本不明、签名非 Valid、服务未运行、浏览器无有效候选、许可缺失/错配均失败关闭。
- 非 Windows、强制 dry-run 或合成 dry-run inspector 始终 `ok=False` 并带 `DRY_RUN`；fixture 的正例只证明解析逻辑，不是 Windows 实跑证据。

### 事务与闭路径

- 新增 `SandboxSpec`，完整事务 ID 使用规范 UUID；沙箱名为 `UsEnv_` + 96 bit 事务命名空间，不使用 DefaultBox。
- 默认关闭 Chrome 与 Edge 日常 User Data、桌面、文档、下载，以及两套日常浏览器 HKCU 注册表路径。
- 强制同时存在 `ClosedFilePath` 与 `ClosedKeyPath`；拒绝根目录、通配符、逗号、程序例外、重复项、非规范路径、命令注入及落在关闭目录内的事务档案。
- 不使用 `OpenFilePath`，不复制日常 cookies、历史、扩展、同步或登录态。

### 官方命令计划与回读

- SbieIni：`set Enabled=y`、逐值 `append ClosedFilePath/ClosedKeyPath`、`query` 回读及 `query *` 配置枚举。
- Start：事务 `/box:` 下的浏览器启动、`/listpids`、`/terminate`、`delete_sandbox`。
- 所有命令均为参数数组，无 shell 字符串、无 `/terminate_all`、无宿主浏览器回退。
- 浏览器启动使用事务 `user_data_dir` 和独立 profile，禁用同步/扩展，先打开 `about:blank`，不直接打开业务页面。
- 空配置枚举无法证明目标不存在，因此必须看到 `GlobalSettings` 才允许做目标缺席判断；配置回读比较完整值集合，PID 解析检查数量、格式、范围和唯一性。

官方语法依据：
- https://sandboxie-plus.github.io/sandboxie-docs/Content/ClosedFilePath/
- https://sandboxie-plus.github.io/sandboxie-docs/Content/ClosedKeyPath/
- https://sandboxie-plus.github.io/sandboxie-docs/Content/Enabled/
- https://sandboxie-plus.github.io/sandboxie-docs/Content/SbieIniCommandLine/
- https://sandboxie-plus.github.io/sandboxie-docs/Content/StartCommandLine/
- https://sandboxie-plus.github.io/sandboxie-docs/Content/FrequentlyAskedQuestions/

## 2. 离线测试与回归

- 新增 90 项离线故障注入：**90/90 PASS，failures=0**；连续两次 rc=0 且 92 行输出逐字一致。
- 覆盖家庭版正例、Pro 非依赖、Windows 10/32 位/旧 build、UNKNOWN、许可记录严格类型/来源/build/版本错配、dry-run、查询异常、闭路径缺失/冲突、命令注入、配置枚举歧义、回读缺值/多值、PID 畸形和身份缺失。
- 原核心 `--selftest`：**9/9 PASS**。
- v0.3 `--selftest-v03`：**26/26 PASS**。
- `tools/verify_v01.py`：**PASS 8 / SKIP 0 / FAIL 0**。
- 上述测试在 Linux 完成，无 Windows、Sandboxie、真实浏览器、节点或系统修改。

## 3. 可重放证据与哈希

在仓库根目录运行：

1. `python3 results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-test.py`
2. 在 `us-env/` 运行 `python3 -m us_env.main --selftest`
3. 在 `us-env/` 运行 `python3 -m us_env.main --selftest-v03`
4. 在 `us-env/` 运行 `python3 tools/verify_v01.py`

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `us-env/us_env/sandboxie_backend.py` | 562 | `7f81cd9b3c27ef0b9c2e886b8125cda27124bf2acffd8df00eb092677b415ebe` |
| `results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-test.py` | 221 | `585a110862a0bcbf7c40170a356533e0f1cc7a042b8e667cb46250b937ec5240` |
| `results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-test.txt` | 92 | `70b64bbe69e7352f8d566d1fc859eaddded4c0c1e3e68f08a5c0b003bc142f99` |
| `results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-regressions.txt` | 61 | `5d06263ed7753af4a935f697ce66d30a58a4362e848aa9b6afec45bd37fb4dd5` |

## 4. 明确未完成与后续验证

- 本轮只生成命令计划，未执行 SbieIni 写入、Start 启动、终止或删除，未安装 Sandboxie；`apply.py`、GUI、diagnostics、历史设计和 agent-hub 均未改。
- SbieIni/Start 的零退出码没有被当作成功。真实执行器必须做写入前后回读；终止需进程证据，删除需等待异步阶段并核实本事务文件根，不得仅凭 rc=0。
- 当前进程身份函数只核对事务沙箱枚举与预期 PID；映像路径、StartTime 和实际浏览器进程归属仍需 Windows 执行器补证。
- `query` 回读不等于完整有效配置或磁盘持久化证明，必须补物理 INI/驱动侧核对及 Canary 拒绝读取、注册表、来宾 IP/DNS、53 阻断和故障回滚实验。
- 未提交任何真实部署记录或许可结论。只有真实 Windows 家庭版门禁、适配器执行器和全项验收完成后，才能开放正式一键入口。
