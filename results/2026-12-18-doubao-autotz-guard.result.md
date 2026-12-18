# 任务结果：后台时区守护隔离态门禁与独立同步快照（GAP-3）

来源任务：`tasks/2026-12-18-doubao-autotz-guard.md`
认领提交：`1542256`
执行环境：云端 Linux，全部强制 `USENV_DRY_RUN=1`、`USENV_PROBE_LIVE=0`。

## 1. 实现内容

### 1.1 隔离态门禁（复用既有 apply-state，不新增状态文件）

- `us-env/us_env/apply.py:675–708` 新增 `isolation_active()` / `clear_isolation_active()`。门禁只是既有 `apply-state.json`（dry-run 为既有内存快照）中的 `isolation_active` 字段；缺失、损坏或字段不是 `True` 时均失败关闭。
- `apply.py:751–757` 仅在七步流程及 `verify()` 成功后写入 `isolation_active=True`。状态写入成功后才让内存门禁生效；写标志失败会进入既有回滚，不把“部分 apply”当成已隔离。
- `apply_clean()` 继续复用 `apply()` 成功链，因此同样只有成功后才置标志。
- `apply.restore()` 成功后通过既有 `backend.clear_state()` 清除状态及门禁；`gui.py:732–750` 的 `quit_app()` 只把门禁字段清为 `False`，**保留原始恢复点**，下一次仍可恢复。

### 1.2 独立同步快照（复用 time-state 体系）

- `us-env/us_env/time_sync.py:437–501` 新增 `has_active_state()` 与 `apply_timezone_only()`：独立同步只修改时区，不调用 NTP configure/resync；`target_ntp_server=""` 明确表示本操作不改 NTP。
- 第一次独立同步前保存原时区、NTP 与 W32Time 服务状态到既有 `time-state.json` / dry-run 内存快照；后续 IP 变化重复同步不会覆盖最早恢复点。已有快照损坏或保存失败时不修改系统。
- 时区设置后执行回读；失败只撤销本次改动，已有恢复点不覆盖，回滚不完整时保留快照供 `restore()` 重试。
- `apply.py:823–864` 的 `sync_timezone_to_exit()` 已接入上述快照与回读。dry-run 只更新内存时区并保存内存快照，返回明确 dry-run 说明。
- `apply.py:867–921` 的普通 `restore()` 能识别独立时区快照：存在时先恢复独立同步，再恢复 apply 快照，避免最终停在中间状态；只有独立时区快照时也支持单独恢复。

### 1.3 触发口径与文档

- `gui.py:752–790` 将巡检拆为 `_auto_tz_allowed()` 和 `_auto_tz_check()`。未通过隔离门禁时，不调用状态采集或时区同步。
- 保持原省电语义：**只有出口 IP 变化才进入同步判断**；同一 IP 下仅真实时区变化不单独触发。触发后同一 IP 不重复同步。
- 仅按任务授权在 `us-env/PROJECT_DOCS.md:55` 的 §2.2 补实现口径，没有改文档结构，也没有顺手修改 GAP-1/2 的流程描述。

## 2. 新增专项自测（4/4，rc=0）

命令：`python -m us_env.gui --selftest-autotz-guard`

```text
[1/4] OK 未隔离：不读取状态、不调用同步，缺失门禁失败关闭
[2/4] OK 隔离成功：IP 变化且时区不同才触发；同一 IP 不重复触发
[3/4] OK 独立同步快照：仅改内存时区、不改 NTP，重复同步保留最早原值
[4/4] OK restore 后不再触发；退出清标志但保留恢复点，仍可完整恢复
=== 后台时区门禁专项自测通过 4/4（纯内存 dry-run；零真实时区/网络修改）===
```

测试使用文档保留网段 `198.51.100.10` 和 `.invalid` 合成节点，不包含真实节点、订阅或凭据。测试在恢复后主动清空 `_last_auto_ip`，排除“同 IP 不触发”的干扰，证明阻断来自门禁。

## 3. 回归矩阵

可重放器依次执行七组命令，逐组检查退出码及关键输出；实际汇总：**PASS 7/7，FAIL 0**。

| 项目 | 实际结果 | rc |
|---|---:|---:|
| GAP-3 门禁专项 | 4/4 | 0 |
| `python -m us_env.gui --selftest` | 6/6 | 0 |
| `python -m us_env.gui --selftest-v03-gui` | 9/9（其内部 main v0.3 26/26） | 0 |
| `python -m us_env.apply --selftest` | 9/9 | 0 |
| `python -m us_env.dns --selftest` | 9/9 | 0 |
| `python -m us_env.time_sync --selftest` | 11/11 | 0 |
| `python tools/verify_v01.py` | PASS 8 / SKIP 0 / FAIL 0 | 0 |

`verify_v01` 的 8/0 是本次 Linux 环境的实际输出（tkinter 可导入），不冒充任务所述 Windows 7/1 口径。完整 stdout/stderr、逐项断言和 rc 见证据文件。

## 4. 证据与 LF SHA-256

- 重放脚本：`results/evidence/2026-12-18-doubao-autotz-guard-regression.py`
  SHA-256：`375232b4c0694d08190051a4ac75c904c8752e76583cad060a2502bfeab18967`
- 最终原始输出：`results/evidence/2026-12-18-doubao-autotz-guard-regression.txt`
  SHA-256：`ffd194ee4d8a0fd6612896ab0c7468e80540d1870104b0f35f871508d0d75d35`
- 两文件均为 LF，CRLF 计数 0；重放命令：在仓库根目录执行
  `python3 results/evidence/2026-12-18-doubao-autotz-guard-regression.py`

## 5. 边界与待独立验证

- 本轮没有访问真实 GeoIP/NTP/节点网络，没有修改真实时区、DNS、防火墙或代理配置；所有数字均来自实际离线输出。
- 未修改 `agent-hub/`、历史设计文档、沙箱文件，也未处理 GAP-1/2；未申请或填写任何 API key。
- Windows 原生 45 秒 Tk 巡检、跨进程 `apply-state.json` / `time-state.json` 持久化、管理员模式及 PowerShell 文化/地区命令仍需 WorkBuddy 独立复验；本结果不宣称这些真机项目已经通过。
- 建议独立方先在同一 dry-run 边界复跑重放器，再以临时 `USENV_STATE_DIR` 检查状态文件门禁、退出清标志及恢复链；任何真实系统修改都不属于本轮验收。
