# 按新版整体设计文档审计 us-env 并补齐缺口

来源任务：`tasks/2026-12-18-doubao-project-docs-audit.md`

审计对象：`us-env/PROJECT_DOCS.md`（总设计，头提交 `72c7d0b`）及其当时实现

执行环境：Linux vm，Python 3.12.11；强制 `USENV_DRY_RUN=1`、`USENV_PROBE_LIVE=0`

边界：未执行真实 apply/restore、未改 Windows 网络/时区/防火墙、未访问真实节点或订阅；Windows 结果不冒充本轮实跑。

## 1. 总结

- 任务点名的可调用接口均已定位；托盘联动、45 秒巡检另作源码与假后端核对。最终探针列出 34 个入口（含额外对照 `diagnostics.collect()`），逐项行号见 §2。
- `diagnostics.doctor()` 的确缺失，但文档要求的统一只读诊断功能已由 `collect()` 完整实现，属于**公开命名/接线缺口**，不是诊断功能缺失。已补包装，文档保持不变。
- §6 十条命令在修复前、修复后均为 **10/10 rc=0**；最终附加 `verify_v01` 为 **PASS 8 / SKIP 0 / FAIL 0**，realcheck 为 **5/5**。
- 共修三处 us-env 小缺口：`doctor()` 包装及 CLI/GUI 接线、health 自测强制 dry-run、`score_breakdown()` 纯净度计分口径。
- 交付看板另修一处跨任务引用误判：复核任务引用豆包结果作为输入时，不再把该结果误认成复核任务自己的成果；未修改 WorkBuddy 任务或其成果。
- 仍有三组不能当作“小补丁”擅自处理的差异：一键隔离/浏览器档案事务顺序、失败回滚顺序与缓存清理、后台时区守护门禁及触发条件。详见 §6，留给 Muse/专项任务决策。
- 沙箱路线与真机 DNS 泄漏只记录、不定方向、不删代码；本轮没有修改 `PROJECT_DOCS.md`、历史设计文档、沙箱文件或 `agent-hub/`。

## 2. §3 模块接口逐项审计

以下行号是**修复后的最终源码行号**；存在性与关键行为同时核对，不只用 AST 查名字。

| 模块 | 接口与行号 | 结论与证据 |
|---|---|---|
| `tray.py` | `try_focus_existing` 22；`SingleInstanceServer` 32；`WindowsTray` 84 | PASS。默认端口常量 39471 在 19；回环 SHOW 通信在 22–82；Win32 托盘在 84–252。Linux 仅复跑回环自测，未创建真实 Windows 托盘。 |
| `nodes.py` | `discover_configs` 78；`is_noise_node` 137；`node_purity_score` 143；`load_nodes` 360 | PASS。发现、解析、美国节点筛选均存在；文档关键词是代码集合的子集，三档分数实测为 95/70/30。 |
| `health.py` | `probe` 84；`rank` 122；`best` 149；`score_breakdown` 160 | 修复后 PASS。60%/40% 与纯净度加减分进入排序；`score_breakdown` 原先漏算纯净度，导致 GUI 展示分可能与 `rank/best` 不一致，已补齐。 |
| `apply.py` | `apply` 744；`apply_clean` 761；`sync_timezone_to_exit` 775；`restore` 812；`status` 1026 | 接口存在，核心 dry-run 9/9。`apply_clean` 的管理员/残留恢复在 761–772；流程顺序差异单列 §5/§6，不把“接口存在”写成“全流程与图示一致”。 |
| `dns.py` | `query_doh` 256；`apply` 591；`restore` 604 | PASS。DoH、双栈 TCP/UDP 53 阻断、快照恢复与回读均存在；离线 9/9。 |
| `time_sync.py` | `apply` 380；`restore` 431；`status` 454 | PASS。时区/NTP 应用、失败回滚、状态回读存在；纯内存 11/11，未调用真实 Windows 命令或 NTP。 |
| `browser_profile.py` | `apply` 331；`restore` 405；`status` 446；`launch` 509 | PASS。独立档案、语言/WebRTC/定位偏好、停用保留数据和启动入口存在；临时目录 10/10。 |
| `gui.py` | `Backend` 113；`selftest` 552；`v03_selftest` 588；`App` 649；`hide_to_tray` 693；`_tick_auto_tz` 717 | 接口与接线存在。`WM_DELETE_WINDOW` 在 664 接 `hide_to_tray`；托盘服务在 671–691；45 秒续期在 667、737。自检 6/6、v0.3 接线 9/9；未实跑 Windows 原生窗口。 |
| `diagnostics.py` | `collect` 31；`doctor` 119 | **缺口已修**。`collect()` 原本就提供脱敏采集、blockers/unknowns/next_actions；新增 `doctor()` 只是同签名包装并调用 `collect()`，无第二份逻辑。 |

补充：`main.py:106–109` 的 `--doctor` 和 `gui.py:477–482` 的 `Backend.doctor()` 已改用公开 `diagnostics.doctor()`；旧 `collect()` 保留，既有调用方不受影响。

## 3. `diagnostics.doctor()` 定性

1. 基线探针：`diagnostics.doctor: MISSING`，`collect` 存在。
2. `collect()` 返回 `ok/dry_run/platform/python/configuration/sandbox/dns_core/features/blockers/unknowns/collection_errors/next_actions/note`，与文档“统一只读环境诊断与阻塞项汇总、脱敏输出”一致。
3. 因此采用任务指定的第一种处理：新增 `doctor()` 包装，内部调用 `collect()`；没有另造诊断逻辑，也没有改文档去迁就缺失名字。
4. 最终探针用相同合成输入分别调用两者，除 `checked_at` 时间戳外报告逐字段相同；CLI dry-run 和 GUI v0.3 自测均通过。

## 4. §6 十条自测命令实跑

运行器：`results/evidence/2026-12-18-doubao-project-docs-audit-selftests.py`。每条命令独立进程、记录完整 stdout/stderr 和 rc；两轮均强制离线。

| # | 命令 | 修复前 | 修复后 | 最终关键输出 |
|---:|---|---|---|---|
| 1 | `python -m us_env.nodes` | PASS rc=0 | PASS rc=0 | 10/10 |
| 2 | `python -m us_env.health` | PASS rc=0 | PASS rc=0 | 4/4；另验证外部 `USENV_PROBE_LIVE=1` 进入时仍强制 dry-run |
| 3 | `python -m us_env.apply --selftest` | PASS rc=0 | PASS rc=0 | 9/9 |
| 4 | `python -m us_env.dns --selftest` | PASS rc=0 | PASS rc=0 | 9/9 |
| 5 | `python -m us_env.time_sync --selftest` | PASS rc=0 | PASS rc=0 | 11/11 |
| 6 | `python -m us_env.browser_profile --selftest` | PASS rc=0 | PASS rc=0 | 10/10 |
| 7 | `python -m us_env.tray` | PASS rc=0 | PASS rc=0 | 单实例 SHOW 回环正常；零真实托盘窗口 |
| 8 | `python -m us_env.main --selftest-v03` | PASS rc=0 | PASS rc=0 | 26/26 |
| 9 | `python -m us_env.gui --selftest` | PASS rc=0 | PASS rc=0 | 6/6 |
| 10 | `python -m us_env.gui --selftest-v03-gui` | PASS rc=0 | PASS rc=0 | 9/9 |

WorkBuddy 的 Windows 预复核也记录十条 rc=0（`results/evidence/2026-12-18-workbuddy-project-docs-preverify.md`），但那是其证据，**不是豆包本轮 Windows 实跑**；正式独立复核由 WorkBuddy 后续任务完成。

附加最终回归：

- `python tools/verify_v01.py`：PASS 8 / SKIP 0 / FAIL 0，rc=0。
- `python tools/real_machine_check.py --selftest`：5/5，rc=0。
- `python -m us_env.main --doctor --dry-run`：rc=0，公开包装接线可执行。
- 看板跨任务引用专项回归：3/3；内存模拟显示修复只改变当前误认行，其它 86 个任务行的结果映射与状态不变。
- `python3 tools/repo_doctor.py --selftest`：PASS。
- 四个 us-env 修改文件及看板工具 AST 解析通过，`git diff --check` 通过。

## 5. §2 流程核对

### 5.1 一键纯净隔离 A→M

| 文档段 | 结论 | 实际调用链证据 |
|---|---|---|
| A→C：管理员与残留预检、先 restore | PASS | `apply_clean:761–772`；真实 Windows 检查管理员，按 apply/DNS 快照恢复后再 `apply()`。 |
| D→E：加载过滤美国节点、健康度+纯净度选优 | PASS | `gui.Backend.best_node:346–359` → `health.best/rank`；节点伪条目由 `nodes.load_nodes` 过滤。 |
| F→H：快照、切节点、TUN、DoH/53 | PASS | `_apply_with_backend:667–690`；快照先保存，`switch_node → set_tun → set_dns`，DNS 核心并入 set_dns。 |
| I→K：Kill Switch/清缓存 → GeoIP → 时区 → 浏览器档案 | **顺序不一致** | 实际先 `set_region(node)`，再 Kill Switch/清缓存，再 GeoIP/真实时区；浏览器档案不在核心事务内。详见 GAP-1。 |
| L→N：verify，失败回滚 | 部分 PASS | verify 与失败回滚存在，但回滚顺序及失败后清缓存与文档不一致，详见 GAP-2。 |
| M：展示出口/归属/时区/纯净度 | PASS（离线层面） | `gui.py:995–1008` 展示报告字段；Windows 真机内容本轮未验。 |

成功路径假后端实际事件：

`snapshot → save_snapshot → switch_node → set_tun → backend.set_dns → dns_core.apply → set_region(node) → enable_kill_switch → flush_dns_cache → geo → set_region(real) → verify`

### 5.2 托盘与后台守护

- PASS：`127.0.0.1:39471` 在 `tray.py:19,22–47`；`try_focus_existing()` 在 GUI 入口 `gui.py:1148–1150` 调用。
- PASS：关闭按钮接 `hide_to_tray()`，`withdraw()` 真实存在；托盘菜单与单实例服务在 `_start_daemon_services()` 启动。
- PASS：`_tick_auto_tz` 每 45000ms 续期，调用 `collect_status`、时区映射和 `sync_timezone_to_exit`；跨线程结果经队列回 UI。
- **GAP-3**：默认开启的巡检没有“已成功隔离”门禁，且只有 IP 改变才进入同步判断；文档所述“出口 IP 或真实时区变化”并不完全等同实现。独立同步也不写恢复快照。详见 §6。

## 6. 未修缺口与原因

### GAP-1：一键隔离图示顺序与实现不完全一致

- 文档把 Kill Switch/清缓存放在首次时区设置之前，把浏览器档案准备放在 verify 之前。
- 实现先按节点时区 `set_region`（`apply.py:682–686`），再 Kill Switch；真实 GeoIP 后再设一次时区（691–704）。
- 浏览器档案由 `gui.Backend.apply:375–385` 在核心 apply 已返回后另做，失败只记录提示，不触发核心回滚。
- **未修原因**：把档案纳入事务、调整 Kill Switch 首次时区顺序会改变失败语义和回滚边界，不是无契约影响的小修。需 Muse 明确“文档是目标流程还是应改为现状描述”。

### GAP-2：失败回滚顺序与文档不同，失败分支没有再次清 DNS 缓存

- 文档顺序：Kill Switch → DoH/53 → 时区/文化/地区 → Clash → 清 DNS 缓存。
- 失败路径实际：先 `dns_core.restore()`（`apply.py:713–720`），随后 `WindowsBackend.restore()` 内为 Kill Switch → 时区/文化/地区 → Clash（613–640）。
- 假后端最终回滚事件：`dns_core.restore → disable_kill_switch → restore_region → restore_clash_file → clear_state`；失败回滚段没有 `flush_dns_cache`。
- 手动 `restore()` 在 828–836 有清缓存，但不能据此宣称异常回滚也执行了同一步。
- **未修原因**：回滚属于核心事务语义，需专项设计/故障注入验证；本轮只如实记录，不用文档改动掩盖差异。

### GAP-3：后台时区守护门禁和触发条件

- `auto_tz_var` 默认 True（`gui.py:761`），巡检条件只有 real、非 busy、开关开启（717–737），没有 apply 成功状态门禁。
- `_tick_auto_tz` 使用 `ip != _last_auto_ip and win_tz != cur_tz`；同一 IP 下真实时区映射变化或系统时区被外部改动，不会仅因此触发同步。
- `sync_timezone_to_exit()` 直接执行设置且不保存本轮原值（`apply.py:775–809`），普通 restore 无法覆盖这类独立改动。
- 另一个文档措辞差异：该函数只在 `country == "US"` 时追加 `Set-Culture en-US` 和 GeoId 244（792–795）；非美国出口只设置时区，文档未写出这个条件。
- **未修原因**：WorkBuddy 独立评审已把隔离态门禁列为后续专项加固项；本轮不抢做、不与后续派单撞车。触发条件与快照策略应和该专项一起定。

## 7. §4 技术细节结论

- **§4.1 纯净度：修复后 PASS。** 文档列出的伪节点/原生/低倍率关键词均存在，代码另有少量同义扩展；95/70/30 三档与文档一致。`health.W_LATENCY=0.6`、`W_SPEED=0.4`，纯净度加减分为 +0.25/0/-0.35。
- **§4.2 时区跟随：静态实现存在。** 主表与扩展表在 `apply.py:84–106`，`.NET TryConvertIanaIdToWindowsId` 回退在 109–132；`Set-TimeZone/Set-Culture/Set-WinHomeLocation` 在 552–557。未在 Linux 假后端上宣称 Windows 命令执行成功。
- **§4.3 状态目录：PASS。** apply、DNS、time 和 browser-profile 状态路径分别见 `apply.py:396–401`、`dns.py:90–94`、`time_sync.py:87–92`、`browser_profile.py:223–230`，均归到 `%LOCALAPPDATA%\UsEnv\` 体系；真实浏览器档案本身位于对应浏览器 User Data 下。回滚差异见 GAP-2。

纯净度修复的判别性假数据：`rank()` 把“US 原生 ISP”排第一；修复前展示 total 却是原生 0.4、共享 0.6，修复后为原生 **0.65**、共享 **0.25**，与排序一致，并新增 `purity/purity_label/purity_bonus` 说明字段。

## 8. 文档覆盖缺口与现实状态（只记录）

1. **沙箱路线待用户决策。** `PROJECT_DOCS.md` 未提 Sandbox/沙箱，但 `us_env/sandbox_spec.py`、`us_env/preflight.py` 仍存在。本轮没有删除或修改它们，也没有决定 D/A/B/C 路线；沙箱是否仍属总设计范围由用户拍板。
2. **家庭版现实限制。** 既有 2026-12-18 13:43–14:05 真机记录为 Windows 11 家庭版 build 26200，Sandbox 预检 `UNSUPPORTED_EDITION`；离线自测通过不等于该限制消失。
3. **DNS 真机泄漏不得被自测掩盖。** 同一历史记录显示当时出口为日本、EDNS 解析器落中国电信、`dns_leak=true`。本轮未做真实 DNS apply 或复测，因此不宣称当前已经解决；文档的一键能力描述不能替代真机验收。
4. 证据来源：`results/evidence/2026-12-18-workbuddy-user-machine-diagnosis.md`；本审计仅引用其历史结论，未把它伪装成本轮新实跑。

## 9. 本轮实际修改

- `us-env/us_env/diagnostics.py`：新增 `doctor()` 包装；既有 5 项自测中的第 1 项改经公开入口覆盖。
- `us-env/us_env/main.py`、`us-env/us_env/gui.py`：诊断入口切换到 `doctor()`，保留 `collect()` 兼容。
- `us-env/us_env/health.py`：`_selftest()` 包装强制 dry-run 并恢复 LIVE；`score_breakdown()` 纳入纯净度加减分并返回说明字段；既有 4 项自测内增加判别性断言，计数不变。
- `tools/status_board.py`：已有同名任务所属的结果不再被其它任务当作唯一显式别名认领；无同名任务的旧别名回退保留。仅修复看板/索引解析，不改 agent-hub 网关。
- 新增本结果、self review 与可重放证据；未改任何真实系统状态。

探针自身一次失败已保留：最初误把“自测结束后恢复调用前 LIVE=True”断言为“仍为 False”，rc=1；修正的是探针断言，不是放宽实现检查。纯净度修复前的判别性 rc=1 也单独保留，修复后最终探针 rc=0。

## 10. 证据与 LF SHA-256

| 文件（均位于 `results/evidence/`） | 行数 | SHA-256 |
|---|---:|---|
| `2026-12-18-doubao-project-docs-audit-selftests.py` | 75 | `2851fcfd093f652c3ea02aa00227261b30e0203cc86954c6819bd74b00aace80` |
| `2026-12-18-doubao-project-docs-audit-selftests-baseline.txt` | 182 | `099979a39a9320b949bbc5935c9f947167ce19584b939b528972eca1559ab99d` |
| `2026-12-18-doubao-project-docs-audit-selftests-final.txt` | 182 | `bfa81626eb32ba38c73ec370da5a54827722054b587b42e1d9662ed2a5c7f8ef` |
| `2026-12-18-doubao-project-docs-audit-probe.py` | 313 | `4a290a12eda699f1c093c991efbef76e6eadaad7287eee32505e05963a1a41f2` |
| `2026-12-18-doubao-project-docs-audit-probe-baseline.txt` | 95 | `43f8f136d2678bbbef18234931e6488198f0048e29898ae6669cd29d89c5f088` |
| `2026-12-18-doubao-project-docs-audit-probe-final-attempt1-rc1.txt` | 95 | `8e52b64215ebb035b3cbb41727a9dc6468379d28ee0e90650c71ba793c3484c7` |
| `2026-12-18-doubao-project-docs-audit-purity-before.txt` | 97 | `05ecde2afa6f434684b2d2224cad25be1c2977ab6ebca7d2ac70a015c5f3c3ab` |
| `2026-12-18-doubao-project-docs-audit-probe-final.txt` | 102 | `df07cd60e2472668d94a38b26c44219deed73dc05cb7ed8489c912452aa25fe0` |
| `2026-12-18-doubao-project-docs-audit-board-regression.py` | 50 | `ec2a0d06eb926e54757ef64f22cf461534da8e457307a4fa455eec314621d9b7` |
| `2026-12-18-doubao-project-docs-audit-board-regression.txt` | 4 | `ade4aaa6841a85fd6c37c27f1b5e11ad174f7977a0339cf1a50d20a898327e63` |
| `2026-12-18-doubao-project-docs-audit-extra-regression.txt` | 122 | `d2331400f670b24611e773eb7023d69266441d2b807f238ca89e14c6fb0083d5` |

## 11. 结论与后续

本轮已完成接口、流程、技术细节和十条命令的审计，并修复三项可安全补齐的小缺口。剩余 GAP-1/2/3 不是“已解决”，需 Muse 决定事务语义或派专项；沙箱去留由用户决定。Windows 原生 GUI/托盘、真实 63 节点、DoH/防火墙/时区及回滚仍以 WorkBuddy 后续独立复核为准。

最终复核：**2026-12-18T17:23:58+08:00**，已 rebase 纳入远端两份独立评审及 apply/DNS/time 黑屏与编码修复，并在该最新源码上重跑探针和十条自测。任务首块状态已置 done、认领锁已释放。看板为 **87 任务 / 独立评审完成 55 / 待独立评审 28**；WorkBuddy 复核任务正确保持“已派发”，没有误用本结果。`repo_doctor` 为 **87 任务 · 确定问题 0 · 需 Muse 判断 58 · 工具限制 0，rc=0**，自检 PASS，`git diff --check` 通过。
