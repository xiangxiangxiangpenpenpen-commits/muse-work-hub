# 结果：v0.3 功能增强——统一诊断、独立浏览器档案与时间同步

来源任务：`tasks/2026-12-18-doubao-v03-feature-upgrade.md`；用户直接需求登记 `89b7874`、认领 `e914bac`。

## 1. 交付内容

- 新增 `browser_profile.py`（562 行）：Edge/Chrome 独立档案 `BrowserProfile` / `ProfileReport` 与 `apply/status/restore`。只接管带 owner marker 和状态的本模块档案；初始写入 en-US 内容语言，不复制 cookies/cache/登录态，不修改浏览器全局 `Local State`，不联网安装扩展。
- 新增 `time_sync.py`（532 行）：`TimeReport` 与 `apply/status/restore`，支持既有六种美国 IANA 时区、单个 NTP 主机/IP、原 W32Time 配置与服务状态快照、修改后回读、失败回滚和恢复后清理状态。
- 新增 `diagnostics.py`（155 行）：汇总 Python、配置/美国节点数量、Sandbox 禁网预检、DNS 核心状态、功能成熟度、blockers/unknowns/next_actions；只输出数量，不输出节点名、地址、配置路径或订阅内容。
- 修改 `main.py`：保留原 `--status/--apply/--restore/--gui/--selftest`，新增 `--doctor`、Sandbox 预检、浏览器档案、时间管理和 `--selftest-v03`。
- 包版本更新为 **0.3.0**；`README.md` / `QUICKSTART.md` 增加命令与安全边界说明。未改 GUI、DNS、apply、Sandbox 既有实现或 agent-hub。

## 2. 关键行为与失败关闭

### 浏览器档案

1. 仅接受 edge/chrome、1–64 位安全档案名和 en-US；扩展 ID 即使合法也返回 `EXTENSION_INSTALL_UNSUPPORTED`，不静默联网安装。
2. 已存在但无本模块状态的目录返回 `PROFILE_ALREADY_EXISTS`；损坏状态、owner 不符、路径越界均拒绝接管。
3. 新档案使用独占创建、fsync 和原子状态写入；创建失败只清理本轮新文件，出现额外数据则保留并报告回滚不完整。
4. restore 将本模块档案改名为 `.usenv-disabled-*`，**不删除任何浏览数据**；再次 apply 在目标不存在且 owner/语言回读通过时重新启用。
5. 浏览器正常运行会改写 Preferences，因此初始 SHA-256 仅作创建审计，不作为篡改判断；幂等回读只要求 owner 和内容语言一致，且不会覆盖用户其它设置。
6. 启动方式明确为 `msedge.exe --profile-directory=UsEnv-US` 或 `chrome.exe --profile-directory=UsEnv-US`；未声称档案会自动出现在浏览器头像菜单。

### 时区与 NTP

1. 真实后端只用参数数组调用 PowerShell/`tzutil`/`w32tm`/`sc`，无 Shell；NTP 输入拒绝空白、URL、参数串和非法主机名。
2. apply 先保存原时区、NTP 类型/对等点、服务启动模式和运行状态，再修改并回读；Windows 自动添加的 `,0x9` 可与单目标兼容，restore 对原始多 peer 数量、主机和已有标志位逐一核对。
3. 服务已运行时不会重复 `sc start` 造成无谓失败；恢复原本停止的服务时不会错误执行运行态 update。
4. apply 任一阶段失败会恢复原配置并回读；回滚失败保留 `time-state.json`，已有状态时拒绝第二次 apply。
5. dry-run 仅存内存，`last_sync=None`；真实报告的 `last_sync` 是 resync/status 命令成功后的 UTC 记录，不是 NTP 服务器国家或独立时钟误差证明。

### 统一诊断

- `ok=True` 仅表示采集动作完成，不表示应用可用或真机验收通过。代理/断网保护、公网 DoH/DNS 归属、Windows 完整 apply/restore 始终列入未知项。
- 默认 Sandbox 预检使用 `networking=False`，诊断无公网查询、无系统修改；时间 status 不创建状态目录。

## 3. 可重放验证

本轮均在 Linux 云主机以 dry-run、内存后端或临时目录执行，全部 rc=0：

| 验证 | 结果 | 证据 |
|---|---|---|
| `cd us-env && python3 -m us_env.main --selftest-v03` | diagnostics **5/5**、browser_profile **10/10**、time_sync **10/10**，合计 **25/25 PASS** | `...-selftest.txt` |
| `python3 results/evidence/2026-12-18-doubao-v03-feature-upgrade-contract.py` | 静态安全契约 + dry-run CLI 冒烟 **10/10 PASS** | 同名 `.py` / `.txt` |
| `cd us-env && python3 tools/real_machine_check.py --selftest` | **5/5 PASS** | `...-realcheck.txt` |
| `cd us-env && USENV_DRY_RUN=1 python3 -m us_env.apply` | **8/8 PASS**（rebase 纳入远端 GeoIP 兜底修复后重跑） | `...-apply.txt` |
| `cd us-env && USENV_DRY_RUN=1 python3 -m us_env.dns` | **9/9 PASS** | `...-dns.txt` |
| `cd us-env && python3 tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0** | `...-verify-v01.txt` |

测试覆盖：档案输入/归属/幂等/正常 Preferences 改写/停用保留数据/重新启用/冲突/损坏状态/创建故障；时间正反向、非法输入、三个故障点回滚、回滚失败保留状态、并发拒绝、多 peer 比较和敏感字段检查；诊断脱敏和 UNKNOWN；CLI doctor/time/profile/Sandbox/跨进程 dry-run restore。

## 4. 最终文件与 LF 归一化 SHA-256

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `us-env/us_env/browser_profile.py` | 562 | `b3b5d09c39418298c82aa40fdd99542e023d38e817e528cbf1e92f9f549664e7` |
| `us-env/us_env/time_sync.py` | 532 | `f1f79aca8bbc00418a48d3fd24c09cbb1e03a57032bb3c7e43ae2cf25e487fa3` |
| `us-env/us_env/diagnostics.py` | 155 | `0c69b5e8a0fe90b44f902f516ebc87fe57b7d6b4f9ccdcd71a240dcac8bbd7e3` |
| `us-env/us_env/main.py` | 164 | `09391d3459bf8772dfe1b9a9be265833687e8e43650ffcfa115911d45ba5366b` |
| `us-env/us_env/__init__.py` | 9 | `0e89775ee374e308c4ad566c9df3509fd5eff9254459cf06944a04041e15ef0d` |
| `results/evidence/2026-12-18-doubao-v03-feature-upgrade-contract.py` | 112 | `d6614a90f8027254157f0631517f2f107d566cf117508a5ac8c978c713f8abf9` |
| `results/evidence/2026-12-18-doubao-v03-feature-upgrade-contract.txt` | 11 | `3dde4840d6e3ed5925843ff5695e2ced7156589c4585843e691df74cf419a406` |
| `results/evidence/2026-12-18-doubao-v03-feature-upgrade-selftest.txt` | 29 | `4751bd559da428962455ac14742e099ccfd9ab1c732bfa88382af91f46e34f57` |

合并远端修复后的最终回归证据哈希：apply `d421d24cb58fff4ec75a961366c90df12fa24cbc4ddd5bf40ec6330a91e79dfb`、DNS `a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3`、realcheck `3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63`、verify_v01 `4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f`。

## 5. 使用与限制

```bat
cd us-env
python -m us_env.main --doctor --dry-run
python -m us_env.main --profile-apply --browser edge
python -m us_env.main --profile-restore --browser edge
python -m us_env.main --time-apply --timezone America/New_York --ntp-server time.nist.gov
python -m us_env.main --time-restore
python -m us_env.main --selftest-v03
```

- 新功能当前为 **CLI 能力**，未擅自修改 WorkBuddy 的 GUI；真实 Windows 下不加 `--dry-run` 的档案/时间 apply/restore 会修改本机配置。
- 本轮没有启动 Edge/Chrome、执行 Windows 命令或连接真实 NTP；真实浏览器目录兼容性、档案占用时的停用、Windows 权限、W32Time 服务状态与同步输出仍需独立真机复跑。
- 核心代理/TUN/DNS、Sandbox 启动、按应用分流和完整回滚仍未因此次升级变成已验收；v0.3.0 是功能增强开发版，不是正式可投入使用的成品声明。

## 6. 最终仓库验证

- 最终复核时点：**2026-12-18T13:57:57+08:00**。任务首块 front-matter 已置 done，锁已释放，无活跃认领。
- 看板：**78 任务 / 独立评审完成 47 / 待独立评审 27**；本任务显示“待独立评审、self PASS 38/40”。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 78 · 确定问题 0 · 需 Muse 判断 57 · 工具限制 0，rc=0**；selftest PASS，`git diff --cached --check` 通过。
- 最终新增自测与契约在交付代码上重跑并复核 8 个记录哈希一致；提交范围不含 GUI、agent-hub、既有 DNS/apply/Sandbox 实现或真实状态目录。
